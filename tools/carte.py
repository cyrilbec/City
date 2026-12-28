"""Cartes du jeu (greffon VCCarte, chantier M41) : plans dessinés à l'ancienne sur parchemin, tracés ici d'après les données du projet ;
rien n'est téléchargé ni copié d'un autre jeu.

    python tools/carte.py                 les trois quartiers, les pictogrammes et le fond
    python tools/carte.py ville bayou     seulement ceux-là

Lit out/vieux_carre/city.json, out/bayou/plan/hauteur.npy, unreal/VieuxCarre/Data/bayou/ (plan.json, semis) et
la fiche du Garden District (monde/zones/13_garden_district), out/bayou/ue/gd_lieux_lots.json. Écrit unreal/VieuxCarre/Data/carte/ : <quartier>.png, <quartier>_petit.png,
<quartier>.json (lieux, noms, zones), i_<pictogramme>.png, fond.png.

Repère : mètres du plan (x, y vers le haut de la carte) ; dans Unreal X = 100 x, Y = -100 y. « nord » : direction du nord dans ce repère.
Palatino de Windows sert aux titres tracés dans les images (la police n'est pas copiée)."""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage as ndi

from commun import secteur

RACINE = Path(__file__).resolve().parent.parent
DATA = RACINE / "unreal" / "VieuxCarre" / "Data"
OUT = DATA / "carte"
LARGEUR = 4096                                   # pixels des grandes cartes

ENCRE = (62, 38, 20)
ENCRE_PALE = (112, 82, 52)
PAPIER = (222, 199, 154)
BISTRE = (178, 134, 84)
ROUGE = (138, 52, 34)
VERT = (112, 122, 72)
EAU = (146, 163, 148)
EAU_ENCRE = (72, 92, 86)


def police(taille, italique=False):
    for n in (("palai.ttf", "georgiai.ttf") if italique else ("pala.ttf", "georgia.ttf")):
        f = Path("C:/Windows/Fonts") / n
        if f.exists():
            return ImageFont.truetype(str(f), max(6, int(taille)))
    return ImageFont.load_default()


# ------------------------------------------------------------------ papier
def bruit(h, w, maille, graine):
    r = np.random.default_rng(graine)
    g = r.uniform(-1, 1, (h // maille + 3, w // maille + 3)).astype(np.float32)
    im = Image.fromarray(g, mode="F").resize(((w // maille + 3) * maille, (h // maille + 3) * maille), Image.BICUBIC)
    return np.asarray(im)[:h, :w]


def parchemin(w, h, graine=7):
    base = np.zeros((h, w, 3), np.float32) + PAPIER
    t = bruit(h, w, 420, graine) * 13 + bruit(h, w, 110, graine + 1) * 7 + bruit(h, w, 26, graine + 2) * 3.5 + bruit(h, w, 3, graine + 3) * 4
    base += t[..., None] * np.array((1.0, .95, .8), np.float32)
    # taches d'humidité, plus rousses
    tache = np.clip(bruit(h, w, 300, graine + 4) - .35, 0, 1) * 1.6
    base -= tache[..., None] * np.array((8, 18, 24), np.float32)
    # bords brunis
    y = np.minimum(np.arange(h), np.arange(h)[::-1])[:, None]
    x = np.minimum(np.arange(w), np.arange(w)[::-1])[None, :]
    d = np.minimum(x, y).astype(np.float32) + bruit(h, w, 60, graine + 5) * 22
    b = np.clip(1 - d / (min(w, h) * .11), 0, 1) ** 1.8
    base = base * (1 - b[..., None] * .55) + np.array((92, 58, 30), np.float32) * (b[..., None] * .55)
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")


# ------------------------------------------------------------------ toile en mètres
class Toile:
    def __init__(self, emprise, largeur=LARGEUR, graine=7):
        self.x0, self.y0, self.x1, self.y1 = emprise
        self.k = largeur / (self.x1 - self.x0)
        self.w, self.h = largeur, int(round((self.y1 - self.y0) * self.k))
        self.u = largeur / 4096
        self.graine = graine
        self.im = parchemin(self.w, self.h, graine)
        self.d = ImageDraw.Draw(self.im, "RGBA")

    def p(self, x, y):
        return ((x - self.x0) * self.k, (self.y1 - y) * self.k)

    def P(self, L):
        return [self.p(*q[:2]) for q in L]

    def poly(self, L, fond=None, trait=None, e=1):
        q = self.P(L)
        if fond:
            self.d.polygon(q, fill=fond)
        if trait:
            self.d.line(q + [q[0]], fill=trait, width=max(1, int(e)), joint="curve")

    def ligne(self, L, trait, e=1):
        self.d.line(self.P(L), fill=trait, width=max(1, int(e)), joint="curve")

    def rect(self, x0, y0, x1, y1, fond=None, trait=None, e=1):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fond, trait, e)

    def disque(self, x, y, r, fond=None, trait=None, e=1):
        a, b = self.p(x, y)
        r *= self.k
        self.d.ellipse([a - r, b - r, a + r, b + r], fill=fond, outline=trait, width=max(1, int(e)))

    def tirets(self, L, trait, e, plein=3.0, vide=2.0):
        reste, dessine = 0.0, True
        for (ax, ay), (bx, by) in zip(L[:-1], L[1:]):
            n = math.hypot(bx - ax, by - ay)
            s = 0.0
            while s < n - 1e-6:
                pas = min((plein if dessine else vide) - reste, n - s)
                if dessine:
                    self.ligne([(ax + (bx - ax) * s / n, ay + (by - ay) * s / n), (ax + (bx - ax) * (s + pas) / n, ay + (by - ay) * (s + pas) / n)], trait, e)
                s += pas
                reste += pas
                if reste >= (plein if dessine else vide) - 1e-6:
                    reste, dessine = 0.0, not dessine

    def hachures(self, poly, trait, pas=9, e=1):
        q = self.P(poly)
        xs, ys = [a for a, _ in q], [b for _, b in q]
        X0, Y0 = int(min(xs)), int(min(ys))
        W, H = int(max(xs)) - X0 + 2, int(max(ys)) - Y0 + 2
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).polygon([(a - X0, b - Y0) for a, b in q], fill=255)
        t = Image.new("L", (W, H), 0)
        td = ImageDraw.Draw(t)
        for s in range(0, W + H, max(2, int(pas * self.u))):
            td.line([(s, 0), (s - H, H)], fill=255, width=max(1, int(e * self.u)))
        self.im.paste(Image.new("RGB", (W, H), trait[:3]), (X0, Y0), ImageChops.multiply(m, t).point(lambda v: v * trait[3] // 255 if len(trait) > 3 else v))
        self.d = ImageDraw.Draw(self.im, "RGBA")

    def texte(self, t, x, y, taille, couleur=ENCRE + (255,), italique=False, espace=0.0, angle=0.0):
        f = police(taille * self.u, italique)
        esp = espace * taille * self.u
        L = sum(f.getlength(c) for c in t) + esp * max(0, len(t) - 1)
        c = Image.new("RGBA", (int(L) + 20, int(taille * self.u * 1.7) + 10), (0, 0, 0, 0))
        d = ImageDraw.Draw(c)
        s = 10.0
        for ch in t:
            d.text((s, 4), ch, font=f, fill=couleur)
            s += f.getlength(ch) + esp
        if angle:
            c = c.rotate(angle, expand=True, resample=Image.BICUBIC)
        a, b = self.p(x, y)
        self.im.paste(c, (int(a - c.width / 2), int(b - c.height / 2)), c)
        self.d = ImageDraw.Draw(self.im, "RGBA")

    # ---- symboles
    def arbre(self, x, y, r, teinte=VERT, a=190):
        px, py = self.p(x, y)
        R = r * self.k
        d = self.d
        d.ellipse([px - R * .7 + R * .35, py - R * .45 + R * .45, px + R * .7 + R * .35, py + R * .45 + R * .45], fill=ENCRE + (40,))
        d.ellipse([px - R, py - R, px + R, py + R], fill=teinte + (a,), outline=ENCRE + (170,), width=max(1, int(self.u * 1.5)))
        d.arc([px - R * .55, py - R * .6, px + R * .35, py + R * .3], 180, 300, fill=PAPIER + (170,), width=max(1, int(self.u * 1.5)))

    def cypres(self, x, y, h, a=205):
        px, py = self.p(x, y)
        H = h * self.k
        d = self.d
        d.line([(px, py), (px, py - H * .3)], fill=ENCRE + (a,), width=max(1, int(H * .09)))
        d.polygon([(px - H * .26, py - H * .25), (px, py - H), (px + H * .26, py - H * .25)], fill=(88, 102, 62, a), outline=ENCRE + (a,))
        d.line([(px - H * .28, py + 1), (px + H * .28, py + 1)], fill=ENCRE + (a // 2,), width=max(1, int(self.u)))

    def rose(self, x, y, r, nord):
        """Rose des vents, tournée vers le nord du plan."""
        px, py = self.p(x, y)
        R = r * self.k
        d = self.d
        cap = math.atan2(nord[0], nord[1])          # angle du nord depuis le haut de la carte, sens horaire

        def q(a, k):
            return (px + math.sin(cap + a) * R * k, py - math.cos(cap + a) * R * k)
        d.ellipse([px - R * .78, py - R * .78, px + R * .78, py + R * .78], outline=ENCRE + (200,), width=max(2, int(3 * self.u)))
        d.ellipse([px - R * .70, py - R * .70, px + R * .70, py + R * .70], outline=ENCRE + (140,), width=max(1, int(1.5 * self.u)))
        for i in range(32):
            d.line([q(i * math.pi / 16, .70), q(i * math.pi / 16, .78)], fill=ENCRE + (170,), width=max(1, int(1.5 * self.u)))
        for i in list(range(1, 8, 2)) + list(range(0, 8, 2)):
            a = i * math.pi / 4
            long = 1.0 if i % 2 == 0 else .62
            coul = ROUGE if i == 0 else ENCRE
            d.polygon([q(a, long), q(a + math.pi / 4, .17), (px, py)], fill=coul + (255,), outline=coul + (255,))
            d.polygon([q(a, long), q(a - math.pi / 4, .17), (px, py)], fill=PAPIER + (255,), outline=coul + (255,))
        d.ellipse([px - R * .07, py - R * .07, px + R * .07, py + R * .07], fill=BISTRE + (255,), outline=ENCRE + (255,))
        for a, t, k in ((0, "N", 1.24), (math.pi / 2, "E", 1.2), (math.pi, "S", 1.2), (-math.pi / 2, "O", 1.2)):
            X, Y = q(a, k)
            f = police(R * (.3 if t == "N" else .22))
            d.text((X, Y), t, font=f, fill=(ROUGE if t == "N" else ENCRE) + (255,), anchor="mm")

    def echelle(self, x, y, metres):
        for i in range(4):
            a, b = x + i * metres / 4, x + (i + 1) * metres / 4
            h = 7 * self.u / self.k
            self.rect(a, y, b, y + h, ENCRE + (255,) if i % 2 == 0 else PAPIER + (255,), ENCRE + (255,), 2 * self.u)
        self.texte("0", x, y - 24 * self.u / self.k, 30)
        self.texte(f"{metres} m", x + metres, y - 24 * self.u / self.k, 30)

    def cadre(self):
        d, u = self.d, self.u
        for m, e in ((26, 7), (44, 2)):
            d.rectangle([m * u, m * u, self.w - m * u, self.h - m * u], outline=ENCRE + (235,), width=max(1, int(e * u)))
        for cx, cy in ((44, 44), (self.w / u - 44, 44), (44, self.h / u - 44), (self.w / u - 44, self.h / u - 44)):
            X, Y = cx * u, cy * u
            d.ellipse([X - 16 * u, Y - 16 * u, X + 16 * u, Y + 16 * u], fill=PAPIER + (255,), outline=ENCRE + (255,), width=max(1, int(3 * u)))
            d.ellipse([X - 6 * u, Y - 6 * u, X + 6 * u, Y + 6 * u], fill=ROUGE + (255,))

    def cartouche(self, x, y, titre, sous):
        f, g = police(92 * self.u), police(38 * self.u, True)
        W = max(f.getlength(titre), g.getlength(sous)) + 130 * self.u
        H = 190 * self.u
        px, py = self.p(x, y)
        d, u = self.d, self.u
        d.rectangle([px - W / 2, py - H / 2, px + W / 2, py + H / 2], fill=(230, 210, 168, 240), outline=ENCRE + (255,), width=max(1, int(5 * u)))
        d.rectangle([px - W / 2 + 12 * u, py - H / 2 + 12 * u, px + W / 2 - 12 * u, py + H / 2 - 12 * u], outline=ENCRE + (180,), width=max(1, int(1.5 * u)))
        d.text((px, py - 26 * u), titre, font=f, fill=ENCRE + (255,), anchor="mm")
        d.text((px, py + 54 * u), sous, font=g, fill=ROUGE + (255,), anchor="mm")

    def ecrit(self, nom):
        self.cadre()
        im = self.im.filter(ImageFilter.UnsharpMask(1.2, 40, 2))
        im.save(OUT / f"{nom}.png", optimize=True)
        im.resize((self.w // 2, self.h // 2), Image.LANCZOS).save(OUT / f"{nom}_petit.png", optimize=True)


def lieu(L, ident, nom, texte, x, y, icone, **k):
    L.append(dict(id=ident, nom=nom, texte=texte, x=round(float(x), 2), y=round(float(y), 2), icone=icone, **k))


def ecrit_json(nom, t, **k):
    d = dict(image=nom, emprise=[t.x0, t.y0, t.x1, t.y1], **k)
    (OUT / f"{nom}.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


# ================================================================== Vieux Carré
def ville():
    C = json.loads((RACINE / "out/vieux_carre/city.json").read_text(encoding="utf-8"))
    bx0, by0, bx1, by1 = C["bounds"]
    nd = math.radians(C.get("north_deg", 0))
    nord = [round(-math.sin(nd), 4), round(math.cos(nd), 4)]          # même convention que blender/vegetal_mur.py
    t = Toile((-790, -520, 790, 420), graine=11)
    d = t.d
    # ---- faubourgs au-delà du plan
    r = np.random.default_rng(3)
    for x in np.arange(t.x0 + 12, t.x1 - 12, 19.0):
        for y in np.arange(-326, t.y1 - 12, 17.0):
            if bx0 - 8 < x < bx1 + 8 and y < by1 + 8:
                continue
            if r.random() < .72:
                w, h = r.uniform(7, 14), r.uniform(6, 12)
                a, b = x + r.uniform(-3, 3), y + r.uniform(-3, 3)
                t.rect(a, b, a + w, b + h, BISTRE + (52,), ENCRE_PALE + (80,), t.u)
    # ---- fleuve
    rive = -414.0
    t.rect(t.x0, t.y0, t.x1, rive, EAU + (235,))
    for k, dy in enumerate((3.0, 7.5, 13.5, 22.0)):
        xs = np.arange(t.x0, t.x1 + 8, 8.0)
        t.ligne([(x, rive - dy + .8 * math.sin(x / 17 + k)) for x in xs], EAU_ENCRE + (200 - 40 * k,), (3 - .5 * k) * t.u)
    for _ in range(420):
        x, y = r.uniform(t.x0 + 20, t.x1 - 20), r.uniform(t.y0 + 12, rive - 24)
        t.ligne([(x + i * 1.6, y + .9 * math.sin(i * 1.3)) for i in range(8)], EAU_ENCRE + (110,), 1.6 * t.u)
    t.ligne([(t.x0, rive), (t.x1, rive)], ENCRE + (255,), 4 * t.u)
    # ---- berge : herbe, promenade, arbres
    t.rect(bx0, rive, bx1, by0 - 2, VERT + (70,))
    t.tirets([(bx0, -381), (bx1, -381)], ENCRE_PALE + (230,), 3 * t.u, 7, 4)
    for x in np.arange(bx0 + 10, bx1, 23.0):
        t.arbre(x + r.uniform(-4, 4), -398 + r.uniform(-5, 5), r.uniform(2.6, 4.2))
    # ---- îlots et bâtiments
    for b in C["blocks"]:
        P = b["slab"]["pts"]
        t.poly(P, (207, 178, 128, 235), ENCRE + (235,), 2.6 * t.u)
    for b in C["buildings"]:
        for v in b["volumes"]:
            main = v.get("role", "main") == "main"
            t.poly(v["poly"]["pts"], BISTRE + (255 if main else 190,), ENCRE + (190,), 1.3 * t.u)
    for p in C["props"]:
        if p["type"] == "courtyard_tree":
            t.arbre(p["pos"][0], p["pos"][1], 2.0 * p.get("scale", 1), a=170)
    # ---- monuments
    for m in C["landmarks"]:
        ox, oy = m["origin"][:2]
        w, dp = m["width"], m["depth"]
        if m["type"] == "jackson_square":
            x0, x1, y0, y1 = ox - w / 2, ox + w / 2, oy, oy + dp
            t.rect(x0 + 2, y0 + 2, x1 - 2, y1 - 2, (158, 166, 110, 255), ENCRE + (255,), 3 * t.u)
            cx, cy = ox, (y0 + y1) / 2
            for a, b in (((x0 + 4, y0 + 4), (x1 - 4, y1 - 4)), ((x0 + 4, y1 - 4), (x1 - 4, y0 + 4)), ((cx, y0 + 3), (cx, y1 - 3)), ((x0 + 3, cy), (x1 - 3, cy))):
                t.ligne([a, b], PAPIER + (255,), 9 * t.u)
            for rr in (34, 16):
                t.disque(cx, cy, rr, None, PAPIER + (255,), 9 * t.u)
            t.disque(cx, cy, 10, (150, 160, 108, 255), ENCRE + (200,), 2 * t.u)
            t.disque(cx, cy, 2.6, ROUGE + (255,))
            for i in range(44):
                a = i / 44 * math.tau
                t.arbre(cx + 40 * math.cos(a) * 1.0, cy + 40 * math.sin(a), 2.6, a=215)
        elif m["type"] == "st_louis_cathedral":
            x0, y0 = ox, oy
            # presbytère et Cabildo de part et d'autre, nef et trois clochers
            for s in (-1, 1):
                t.rect(ox + s * 15, y0, ox + s * 44, y0 + 34, (166, 112, 80, 255), ENCRE + (255,), 2 * t.u)
                t.rect(ox + s * 22, y0 + 9, ox + s * 37, y0 + 25, (207, 178, 128, 255), ENCRE + (180,), 1.5 * t.u)
            t.rect(ox - 12, y0 + 2, ox + 12, y0 + 66, ROUGE + (255,), ENCRE + (255,), 3 * t.u)
            t.rect(ox - 17, y0 + 38, ox + 17, y0 + 52, ROUGE + (255,), ENCRE + (255,), 3 * t.u)
            t.ligne([(ox, y0 + 6), (ox, y0 + 62)], PAPIER + (220,), 3 * t.u)
            for dx, rr in ((0, 6.5), (-11, 4.6), (11, 4.6)):
                t.disque(ox + dx, y0 + 4, rr, (96, 74, 66, 255), ENCRE + (255,), 2.5 * t.u)
                t.disque(ox + dx, y0 + 4, rr * .22, PAPIER + (255,))
        elif m["type"] == "napoleon_house":
            t.rect(ox - 6.3, oy, ox + 6.3, oy + dp, ROUGE + (255,), ENCRE + (255,), 2.5 * t.u)
    t.rose(-685, -462, 33, nord)
    t.echelle(500, -490, 200)
    t.cartouche(-430, -462, "Le Vieux Carré", "La Nouvelle-Orléans")
    t.ecrit("ville")

    # ---- noms, lieux, zones
    noms = []
    francais = {"Canal St": "Canal Street", "Esplanade Ave": "Avenue Esplanade", "N Rampart St": "Rue du Rempart", "Ursulines Ave": "Rue des Ursulines",
                "Governor Nicholls St": "Rue Governor Nicholls", "Barracks St": "Rue des Casernes", "St. Louis St": "Rue Saint-Louis", "St. Peter St": "Rue Saint-Pierre",
                "St. Ann St": "Rue Sainte-Anne", "St. Philip St": "Rue Saint-Philippe", "Royal St": "Rue Royale", "Chartres St": "Rue de Chartres",
                "Orleans St": "Rue d'Orléans", "Dumaine St": "Rue Dumaine", "Toulouse St": "Rue de Toulouse", "Burgundy St": "Rue de Bourgogne", "Dauphine St": "Rue Dauphine"}
    par_rue = {}
    for c in C["centerlines"]:
        for a, b in zip(c["pts"][:-1], c["pts"][1:]):
            par_rue.setdefault(c["street"], []).append((a, b))
    for rue, segs in par_rue.items():
        n = francais.get(rue, "Rue " + rue.replace(" St", ""))
        horiz = sum(abs(b[0] - a[0]) for a, b in segs) > sum(abs(b[1] - a[1]) for a, b in segs)
        k = 0 if horiz else 1
        lo = min(min(a[k], b[k]) for a, b in segs)
        hi = max(max(a[k], b[k]) for a, b in segs)
        autre = float(np.median([(a[1 - k] + b[1 - k]) / 2 for a, b in segs]))
        for f in ((.17, .50, .83) if hi - lo > 700 else (.3, .75)):
            s = lo + f * (hi - lo)
            x, y = (s, autre) if horiz else (autre, s)
            noms.append(dict(t=n, x=round(x, 1), y=round(y, 1), a=0 if horiz else 90, taille=11.5, zmin=2.0 if rue not in ("Canal St", "Royal St", "Bourbon St", "Decatur St", "Chartres St") else 1.6,
                             genre="rue"))
    # quartiers : grille au pas de 8 m d'après la parcelle la plus proche
    quartiers = {"Canal Street": "Canal Street", "Bourbon et Royal": "Bourbon et Royal", "Cœur créole": "Le Cœur créole", "Lac résidentiel": "Faubourg du Lac"}
    cen, qui = [], []
    for p in C["parcels"]:
        q = quartiers.get(p.get("district"))
        if q:
            cen.append(np.mean(p["poly"]["pts"], axis=0))
            qui.append(list(quartiers.values()).index(q))
    from scipy.spatial import cKDTree
    pas = 8.0
    nx, ny = int((bx1 - bx0) // pas) + 1, int((by1 - by0) // pas) + 1
    gx, gy = np.meshgrid(bx0 + (np.arange(nx) + .5) * pas, by0 + (np.arange(ny) + .5) * pas)
    arbre = cKDTree(np.array(cen))
    _, i = arbre.query(np.c_[gx.ravel(), gy.ravel()], k=9)
    vote = np.array(qui)[i]
    G = np.array([np.bincount(v, minlength=4).argmax() for v in vote]).reshape(ny, nx)
    for j, q in enumerate(quartiers.values()):
        m, n = ndi.label(G == j)
        if not n:
            continue
        tailles = ndi.sum(np.ones_like(G), m, range(1, n + 1))
        g = int(np.argmax(tailles)) + 1
        dist = ndi.distance_transform_edt(np.pad(m == g, 1))[1:-1, 1:-1]
        # à l'écart des lieux marqués, dont les noms ne doivent pas être couverts
        loin = np.ones_like(dist)
        for lx, ly in ((4.85, -197), (4.6, -272.8), (-250.3, -201), (4.65, -381), (357, -113.5), (64, -5.2)):
            loin *= np.clip(np.hypot((gx - lx) / 2.2, gy - ly) / 75, 0, 1) ** 2
        cy, cx = np.unravel_index(np.argmax(dist * loin), dist.shape)
        x, y = float(gx[cy, cx]), float(gy[cy, cx])
        if q == "Canal Street":
            noms.append(dict(t=q.upper(), x=bx0 + 18, y=20, a=90, taille=17, zmax=2.4, genre="quartier"))
        else:
            noms.append(dict(t=q.upper(), x=round(x, 1), y=round(y, 1), a=0, taille=19, zmax=2.4, genre="quartier"))
    noms.append(dict(t="FLEUVE MISSISSIPPI", x=190, y=-458, a=0, taille=24, genre="eau"))
    noms.append(dict(t="La berge", x=-230, y=-381, a=0, taille=13, zmin=1.3, genre="eau"))
    L = []
    lieu(L, "cathedrale", "St. Louis Cathedral", "Trois flèches au-dessus de la place, et les vitraux dans la nef.", 4.85, -197, "cathedrale", r=32, repere=True)
    lieu(L, "jackson", "Jackson Square", "Les grilles, les palmiers, les artistes et le général à cheval.", 4.6, -272.8, "place", r=48, repere=True)
    lieu(L, "napoleon", "Napoleon House", "La vieille maison d'angle au belvédère, café à toute heure.", -250.3, -201, "cafe", r=20, repere=True)
    lieu(L, "berge", "Levee Promenade", "La berge du fleuve, au grand air.", 4.65, -381, "ancre", r=34, repere=True)
    lieu(L, "camionnette", "River Road Truck", "Garée rue Decatur, côté berge : elle emmène sur la route du fleuve.", -12, -334, "ancre", r=9, repere=True)
    lieu(L, "royale", "Rue Royale", "Les galeries de fonte et les vitrines d'antiquaires.", 357, -113.5, "maison", r=22, repere=True)
    lieu(L, "bourbon", "Rue Bourbon", "Les enseignes, la foule et la musique.", 64, -5.2, "musique", r=22, repere=True)
    lieu(L, "librairie", "Pirate's Alley Books", "Des livres du sol au plafond, et une petite cour derrière.", -11.2, -172.4, "livre", r=9, zmin=1.5)
    lieu(L, "delery", "Delery's Antiques", "Antiquités de la rue Royale.", 4.9, -112.2, "clef", r=9, zmin=1.5)
    f = RACINE / "unreal/VieuxCarre/Data/commerces.json"
    if f.exists():
        genres = {"bar": ("Bar", "verre"), "patisserie": ("Pâtisserie", "gateau"), "librairie": ("Librairie", "livre"), "antiquaire": ("Antiquaire", "clef"),
                  "disquaire": ("Disquaire", "musique"), "curiosites": ("Curiosités", "clef")}
        vus = []
        for s in json.loads(f.read_text(encoding="utf-8"))["salles"]:
            if s["genre"] not in genres:
                continue
            x, y = s["porte"][0] / 100, -s["porte"][1] / 100
            if any(math.hypot(x - a, y - b) < 26 and g == s["genre"] for a, b, g in vus):
                continue
            vus.append((x, y, s["genre"]))
            n, ic = genres[s["genre"]]
            rue = francais.get(s["rue"], s["rue"])
            lieu(L, f"com{s['id']}", f"{n}, {rue[0].lower() + rue[1:] if rue.startswith(('Rue', 'Avenue')) else rue}", "", x, y, ic, zmin=2.8, petit=True)
    zones = [dict(nom=l["nom"], x=l["x"], y=l["y"], r=l["r"]) for l in L if l.get("r") and l["id"] not in ("royale", "bourbon")]
    zones += [dict(nom="Jackson Square", rect=[-42.4, -321, 51.5, -224])]
    zones += [dict(nom="La berge du Mississippi", rect=[bx0, -414, bx1, -331], large=True)]
    zones += [dict(nom="Le Mississippi", rect=[-1610, -1014, 1610, -414], large=True)]
    ecrit_json("ville", t, nord=nord, titre="Vieux Carré", quartier="Vieux Carré", ailleurs="Les faubourgs", noms=noms, lieux=L, zones=zones,
               grille=dict(x0=bx0, y0=by0, pas=pas, nx=nx, ny=ny, noms=list(quartiers.values()), cases="".join(str(v) for v in G.ravel())))


# ================================================================== bayou
def bayou():
    P = secteur.plat("bayou", monde=False)
    H = np.load(RACINE / "out/bayou/plan/hauteur.npy")[::-1]          # ligne 0 = nord
    t = Toile((-262, -55, 1262, 865), graine=23)
    # ---- terre et eau
    W, Hh = int(P["lx"] * t.k), int(P["ly"] * t.k)
    h = np.asarray(Image.fromarray(H.astype(np.float32), mode="F").resize((W, Hh), Image.BILINEAR))
    eau = h < 0
    eau = ndi.binary_opening(eau, iterations=1)
    a, b = (int(v) for v in t.p(0, P["ly"]))
    zone = np.array(t.im.crop((a, b, a + W, b + Hh)), np.float32)
    terre = ~eau
    zone[terre] = zone[terre] * .72 + np.array((148, 142, 92), np.float32) * .28
    haut = terre & (h > .45)
    zone[haut] = zone[haut] * .75 + np.array((170, 132, 80), np.float32) * .25
    fond = np.clip(-h / 1.8, 0, 1)
    teinte = np.array((160, 174, 154), np.float32) * (1 - fond[..., None]) + np.array((122, 146, 140), np.float32) * fond[..., None]
    zone[eau] = zone[eau] * .22 + teinte[eau] * .78
    # ondes le long des rives, puis trait de côte
    d = ndi.distance_transform_edt(eau)
    for dist, force in ((7, .75), (15, .5), (27, .3)):
        anneau = eau & (np.abs(d - dist * t.u) < 1.3 * t.u)
        zone[anneau] = zone[anneau] * (1 - force) + np.array(EAU_ENCRE, np.float32) * force
    cote = eau & (d <= 3.2 * t.u)
    zone[cote] = ENCRE
    t.im.paste(Image.fromarray(np.clip(zone, 0, 255).astype(np.uint8)), (a, b))
    t.d = ImageDraw.Draw(t.im, "RGBA")
    t.rect(0, 0, P["lx"], P["ly"], None, ENCRE + (120,), 2 * t.u)
    r = np.random.default_rng(5)

    def semis(nom):
        return np.concatenate([np.zeros((0, 3))] + [np.fromfile(f, np.float32).reshape(-1, 7)[:, :3] for f in sorted(secteur.dossier("bayou").rglob(nom + ".bin"))])

    def clairseme(noms, ecart):
        pris, grille = [], {}
        pts = np.concatenate([semis(n) for n in noms])
        for i in r.permutation(len(pts)):
            x, y = pts[i, 0], pts[i, 1]
            c = (int(x // ecart), int(y // ecart))
            if all(math.hypot(x - u, y - v) >= ecart for i2 in (-1, 0, 1) for j2 in (-1, 0, 1) for u, v in grille.get((c[0] + i2, c[1] + j2), ())):
                grille.setdefault(c, []).append((x, y))
                pris.append((x, y))
        return pris
    # touffes de marais (roseaux)
    for x, y in clairseme(("roseaux0", "roseaux1", "roseaux2"), 6.5):
        for dx, hh in ((-1.3, 2.6), (0, 3.4), (1.3, 2.4)):
            t.ligne([(x + dx * .5, y), (x + dx, y + hh)], ENCRE_PALE + (170,), 1.6 * t.u)
    for x, y in clairseme(("nenuphar0", "nenuphar1", "nenuphar2", "nenuphar3", "nenuphar4", "nenuphar5", "nenuphar6"), 8.0):
        t.disque(x, y, 1.3, VERT + (200,), ENCRE + (140,), t.u)
    arbres = [("c", x, y) for x, y in clairseme(tuple(f"cypres{i}" for i in range(9)), 9.5)] + [("q", x, y) for x, y in clairseme(("chene5", "chene6", "chene9"), 8.0)]
    for g, x, y in sorted(arbres, key=lambda q: -q[2]):
        if g == "c":
            t.cypres(x, y, r.uniform(9.0, 12.5))
        else:
            t.arbre(x, y, r.uniform(3.4, 4.6))
    for sentier in P["sentiers"]:
        t.tirets(sentier, ROUGE + (230,), 4.5 * t.u, 6, 4)
    q = P["passerelle"]
    t.ligne(q, ENCRE + (255,), 9 * t.u)
    t.tirets(q, PAPIER + (255,), 5 * t.u, 2.2, 1.4)
    for pa, pb, _ in P["ponts"]:
        t.ligne([pa, pb], ENCRE + (255,), 20 * t.u)
        t.ligne([pa, pb], (205, 170, 120, 255), 12 * t.u)
        t.tirets([pa, pb], ENCRE + (255,), 12 * t.u, .5, 2.6)

    def maison(x, y, w, dp, angle=0.0, toit=(112, 82, 66)):
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        Q = lambda u, v: (x + c * u - s * v, y + s * u + c * v)
        t.poly([Q(-w / 2, -dp / 2), Q(w / 2, -dp / 2), Q(w / 2, dp / 2), Q(-w / 2, dp / 2)], toit + (255,), ENCRE + (255,), 2.5 * t.u)
        t.ligne([Q(-w / 2 + 2, 0), Q(w / 2 - 2, 0)], ENCRE + (255,), 2 * t.u)
    vx, vy = P["village"]
    for cx, cy, w, dp, a in ((52, 7, 17, 13, 0), (93, 5.5, 13.5, 11.5, -32), (7, 4.5, 15, 12.4, 14)):
        maison(vx + cx, vy + cy, w, dp, a)
    maison(284, 356, 9, 16, 0, (214, 204, 180))                       # la chapelle
    t.ligne([(284, 364), (284, 371)], ENCRE + (255,), 3 * t.u)
    t.ligne([(281.5, 368.5), (286.5, 368.5)], ENCRE + (255,), 3 * t.u)
    for dx, dy in ((-16, -6), (-12, -10), (-19, -13), (-9, -5), (-15, -17), (12, -8), (16, -13)):
        t.rect(284 + dx - .9, 352 + dy - 1.6, 284 + dx + .9, 352 + dy + 1.6, (232, 222, 200, 255), ENCRE + (255,), 1.4 * t.u)
    for u, v in (((598, 312), (618, 312)), ((598, 312), (598, 326)), ((618, 312), (618, 321)), ((598, 326), (607, 326))):
        t.ligne([u, v], ENCRE + (255,), 8 * t.u)
    t.disque(622, 328, 2.6, ROUGE + (255,), ENCRE + (255,), 2 * t.u)
    nord = [0.0, 1.0]
    t.rose(-120, 740, 56, nord)
    t.echelle(1030, -20, 200)
    t.cartouche(1090, 805, "Le Bayou Saint-Jean", "et le marais des cyprès")
    t.ecrit("bayou")

    noms = [dict(t="BAYOU SAINT-JEAN", x=196, y=187, a=-25, taille=18, genre="eau"), dict(t="Cathedral Channel", x=470, y=232, a=80, taille=12, zmin=1.5, genre="eau"),
            dict(t="The Cut", x=745, y=472, a=10, taille=12, zmin=1.5, genre="eau"), dict(t="Lightning Bug Channel", x=668, y=520, a=-55, taille=11, zmin=1.8, genre="eau"),
            dict(t="LE MARAIS DES CYPRÈS", x=375, y=645, a=0, taille=20, zmax=2.6, genre="quartier"), dict(t="LE VILLAGE", x=500, y=92, a=0, taille=17, zmax=2.6, genre="quartier"),
            dict(t="LES LEVÉES", x=545, y=265, a=0, taille=15, zmax=2.6, genre="quartier")]
    icones = {"Waltz Pilings": ("village", "village"), "Humpback Bridge": ("pont", "pont"), "Bayou Oak Lane": ("chenes", "arbre"),
              "Our Lady of the Bayou": ("chapelle", "chapelle"), "Lost Walkway": ("passerelle", "pont"), "Swallowed Sugar Works": ("sucrerie", "ruine"),
              "Cypress Cathedral": ("nef", "cypres"), "Yellow Lotus Lake": ("lotus", "lotus"), "Heron Island": ("herons", "heron"),
              "Belle Aurore Wreck": ("epave", "epave"), "Fisherman's Shanty": ("cabane", "cabane"), "Lightning Bug Glade": ("lucioles", "luciole"),
              "Drum Islet": ("rite", "tambour")}
    L = []
    for q in P["lieux"]:
        ident, ic = icones.get(q["nom"], (q["nom"], "place"))
        k = dict(r=30, repere=True)
        if ident == "rite":
            k = dict(r=26, repere=True, secret=True, decouvre=45)
        if q["acces"] == "barque":
            k["barque"] = True
        lieu(L, ident, q["nom"], q["texte"], *q["p"], ic, **k)
    lieu(L, "tombes", "Chapel Graveyard", "Quelques tombes à plaque d'ardoise, que l'eau approche.", 270, 341, "cimetiere", r=9, zmin=1.3)
    lieu(L, "ponton", "Skiff Landing", "La barque attend ici.", 470, 150, "barque", zmin=1.3)
    lieu(L, "faisdodo", "The Fais-Do-Do", "Le soir, on danse sur les planches au son du two-step.", 457, 134, "musique", zmin=1.3)
    zones = [dict(nom=l["nom"], x=l["x"], y=l["y"], r=l["r"], **(dict(secret=l["id"]) if l.get("secret") else {})) for l in L if l.get("r")]
    zones.sort(key=lambda z: z["r"])
    zones += [dict(nom="Le village et le bayou Saint-Jean", rect=[0, 0, 1000, 200], large=True), dict(nom="Le marais des cyprès", rect=[0, 200, 1000, 800], large=True)]
    ecrit_json("bayou", t, nord=nord, titre="Le Bayou", quartier="Bayou", ailleurs="Le marais", noms=noms, lieux=L, zones=zones)


# ================================================================== Garden District
def garden():
    sys.path.insert(0, str(RACINE / "tools"))
    G = secteur.plat("garden", monde=False)                 # la carte à part du quartier
    lots = json.loads((RACINE / "out/bayou/ue/gd_lieux_lots.json").read_text(encoding="utf-8"))["lots"]
    from gd_lieux_pose import PLACES
    t = Toile((-232, -118, 232, 118), graine=31)
    r = np.random.default_rng(9)
    # ---- pelouses, rues et avenue
    t.rect(-216, -77, 216, 78, VERT + (58,))
    for y0, y1 in ((-64, -52), (30, 42)):
        t.rect(-212, y0, 212, y1, (226, 208, 168, 255))
        t.ligne([(-212, y0), (212, y0)], ENCRE + (220,), 3 * t.u)
        t.ligne([(-212, y1), (212, y1)], ENCRE + (220,), 3 * t.u)
    for x0, x1 in ((-124, -112), (-58, -46), (46, 58), (112, 124)):
        t.rect(x0, -64, x1, 42, (226, 208, 168, 255))
        t.ligne([(x0, -52), (x0, -24.7)], ENCRE + (220,), 3 * t.u)
        t.ligne([(x1, -52), (x1, -24.7)], ENCRE + (220,), 3 * t.u)
        t.ligne([(x0, 0), (x0, 30)], ENCRE + (220,), 3 * t.u)
        t.ligne([(x1, 0), (x1, 30)], ENCRE + (220,), 3 * t.u)
    t.rect(-218, -24.7, 218, 0, (226, 208, 168, 255))
    t.rect(-218, -18.6, 218, -6.1, (160, 168, 112, 235), ENCRE + (200,), 2 * t.u)
    for y in (0.0, -24.7):
        t.ligne([(-218, y), (218, y)], ENCRE + (255,), 4 * t.u)
    for v in G["tram"]["voies"]:
        for x in np.arange(-212, 212, 1.5):
            t.ligne([(x, v - 1.05), (x, v + 1.05)], ENCRE_PALE + (200,), 3 * t.u)
        for s in (-.72, .72):
            t.ligne([(-212, v + s), (212, v + s)], ENCRE + (255,), 3 * t.u)
    for x in G["tram"]["arrets"]:
        t.rect(x - 2.5, -8.8, x + 2.5, -7.4, BISTRE + (255,), ENCRE + (255,), 2 * t.u)

    # ---- bâtiments : les murs hauts des boîtes de collision
    def boites(lot, ox, oy, a, mini=2.2, fond=BISTRE):
        c, s = math.cos(a), math.sin(a)
        B = lots[lot]["boites"]
        hauts = [b for b in B if b[2] + b[5] > mini and b[2] - b[5] < 1.6]
        if not hauts:
            return
        pts = []
        for cx, cy, cz, dx, dy, dz, lac, tg in hauts:
            cc, ss = math.cos(lac), math.sin(lac)
            for u, v in ((-dx, -dy), (dx, -dy), (dx, dy), (-dx, dy)):
                X, Y = cx + cc * u - ss * v, cy + ss * u + cc * v
                pts.append((ox + c * X - s * Y, oy + s * X + c * Y))
        from scipy.spatial import ConvexHull
        pts = np.array(pts)
        t.poly(pts[ConvexHull(pts).vertices].tolist(), fond + (255,), ENCRE + (255,), 3 * t.u)

    def maison(x0, y0, x1, y1):
        t.rect(x0, y0, x1, y1, BISTRE + (255,), ENCRE + (255,), 3 * t.u)
        ym = (y0 + y1) / 2
        t.ligne([(x0 + 1.6, ym), (x1 - 1.6, ym)], ENCRE + (230,), 2.5 * t.u)
        for x, e in ((x0, 1.6), (x1, -1.6)):
            t.ligne([(x, y0), (x + e, ym), (x, y1)], ENCRE + (230,), 2 * t.u)
    deja = []
    for m in G["maisons"]:
        x0, y0 = m["min"][:2]
        x1, y1 = m["max"][:2]
        if m["nom"] not in ("cafe", "hotel") and abs(x0) < 45:
            maison(x0, y0, x1, y1)
            maison(x0, -24.7 - y1, x1, -24.7 - y0)          # les maisons d'en face
            deja.append((x0, y0, x1, y1))
    tailles = dict(villa_gothique=(11, 10), villa_shotgun=(6, 16), villa_galerie=(11, 11), villa_neoclassique=(12, 11), villa_creole=(10, 11), villa_double=(10, 14))
    for nom, places in PLACES.items():
        if nom not in tailles:
            continue
        w, dp = tailles[nom]
        for x, y, a in places:
            s = math.cos(a)
            maison(x - w / 2, min(y + s * 7, y + s * (7 + dp)), x + w / 2, max(y + s * 7, y + s * (7 + dp)))
    # les manoirs de l'agrandissement et le jardin des Camélias
    f = RACINE / "out/bayou/ue/ajouts_garden3.json"
    if f.exists():
        for q in json.loads(f.read_text(encoding="utf-8"))["emprises"]:
            maison(*q)
    t.rect(-198, 42, -126, 72, (196, 190, 142, 255), ENCRE + (255,), 4 * t.u)
    for x0, x1 in ((-169, -166), (-158, -155)):
        t.rect(x0, 42, x1, 66, (226, 208, 168, 255))
    t.rect(-163.3, 51.4, -160.7, 63.4, (116, 156, 160, 255), ENCRE + (255,), 3 * t.u)
    t.disque(-162, 47.3, 2.2, (116, 156, 160, 255), ENCRE + (255,), 3 * t.u)
    maison(-168, 66.2, -156, 71)
    # café : pan coupé à l'angle
    t.poly([(59.4, 4.6), (62, 2), (74, 2), (74, 14.6), (59.4, 14.6)], (166, 108, 74, 255), ENCRE + (255,), 3 * t.u)
    # hôtel et piscine
    maison(-101.5, 9, -82, 18.8)
    t.rect(-75.3, 6.5, -62.5, 22, (214, 196, 156, 255), ENCRE + (200,), 2 * t.u)
    t.rect(-73.8, 8, -62.8, 20.5, (116, 156, 160, 255), ENCRE + (255,), 3.5 * t.u)
    for y in (11.5, 15, 17.5):
        t.ligne([(-72, y), (-69, y + .5), (-66, y), (-64.5, y + .3)], PAPIER + (230,), 2 * t.u)
    # cimetière : grille et rangées de caveaux
    t.rect(-44, 42, -2, 78, (190, 180, 140, 255), ENCRE + (255,), 5 * t.u)
    t.tirets([(-44, 42), (-2, 42), (-2, 78), (-44, 78), (-44, 42)], ENCRE + (255,), 12 * t.u, .25, 1.5)
    t.rect(-24.4, 42, -21.6, 76, (226, 208, 168, 255))
    B = lots["cimetiere"]["boites"]
    for cx, cy, cz, dx, dy, dz, lac, tg in B:
        if .7 < cz + dz and dx < 4 and dy < 4 and dx > .35 and dy > .35:
            x, y = cx - 23, cy + 42
            t.rect(x - dx, y - dy, x + dx, y + dy, (238, 228, 204, 255), ENCRE + (255,), 2 * t.u)
            t.ligne([(x, y - dy * .5), (x, y + dy * .6)], ENCRE_PALE + (255,), 2 * t.u)
            t.ligne([(x - dx * .3, y + dy * .2), (x + dx * .3, y + dy * .2)], ENCRE_PALE + (255,), 2 * t.u)
    # ---- arbres
    for nom, L in G["copies"].items():
        if nom.startswith(("gd_chene", "chene")):
            for x, y, z, a, e in sorted(L, key=lambda q: -q[1]):
                if t.x0 + 4 < x < t.x1 - 4 and t.y0 + 4 < y < t.y1 - 4:
                    t.arbre(x, y, 4.2 * e if nom.startswith("gd_") else 3.0 * e, (104, 116, 66), 165 if nom.startswith("gd_") else 190)
    for _ in range(290):
        x, y = r.uniform(-210, 210), r.uniform(-76, 76)
        if (-27 < y < 0.5) or (28 < y < 44) or (-66 < y < -50) or (44 < abs(x) < 60) or (110 < abs(x) < 126) or (abs(x) > 124 and -50 < y < 30) or (-199 < x < -125 and 40 < y < 74) or (-45 < x < -1 and 42 < y < 79) or (-103 < x < -58 and 0 < y < 31) or (-44 < x < 44 and -50 < y < 30) \
                or (57 < x < 76 and 0 < y < 21) or (76 < x < 111 and 0 < y < 31):
            continue
        t.arbre(x, y, r.uniform(1.0, 2.1), a=190)
    nord = [0.0, 1.0]
    t.rose(204, -96, 11, nord)
    t.echelle(120, -106, 40)
    t.cartouche(-176, -94, "Garden District", "Les chênes et le tramway")
    t.ecrit("garden")

    noms = [dict(t="Rue des Tourterelles", x=20, y=36, a=0, taille=13, genre="rue"),
            dict(t="Rue Prytanée", x=-40, y=-58, a=0, taille=13, genre="rue"), dict(t="Rue du Magnolia", x=-52, y=14, a=90, taille=13, genre="rue"),
            dict(t="Rue des Camélias", x=52, y=14, a=90, taille=13, genre="rue"), dict(t="Rue des Lilas", x=118, y=14, a=90, taille=13, genre="rue"),
            dict(t="Rue des Myrtes", x=-118, y=14, a=90, taille=13, genre="rue")]
    L = []
    icones = {"Oak Avenue": ("avenue", "arbre", 0), "Iron Lace House": ("fonte", "maison", 9), "Column House": ("colonnes", "maison", 9),
              "Turret House": ("tourelle", "maison", 9), "Rose Cottage": ("cottage", "maison", 8), "St. Roseline Cemetery": ("cimetiere", "cimetiere", 0),
              "Chez Odalie": ("odalie", "cafe", 9), "Yellow House": ("jaune", "maison", 6), "Shotgun Double": ("double", "maison", 8),
              "Double Gallery House": ("galerie", "maison", 8), "Creole Cottage": ("creole", "maison", 8), "Six Columns": ("neoclassique", "maison", 8),
              "Gable House": ("pignons", "maison", 8), "Belle Cyprière Hotel": ("hotel", "hotel", 12), "Hotel Pool": ("piscine", "piscine", 9)}
    places = {"avenue": (-2, -12.35), "cimetiere": (-23, 60), "odalie": (66.7, 8.3), "hotel": (-91.7, 14), "piscine": (-68.3, 14.2), "fonte": (-11, 15.4),
              "colonnes": (13, 17.3), "tourelle": (-33, 16.2), "cottage": (34, 12)}
    zones = []
    ANCIENS = {'Avenue des Chênes': 'Oak Avenue', 'La maison à la fonte': 'Iron Lace House', 'La maison à colonnes': 'Column House', 'La tourelle': 'Turret House', 'Le cottage rose': 'Rose Cottage', 'Cimetière Sainte-Roseline': 'St. Roseline Cemetery', 'La maison jaune': 'Yellow House', 'La maison à la double galerie': 'Double Gallery House', 'La maison double': 'Shotgun Double', 'La maison créole': 'Creole Cottage', 'La maison aux colonnes': 'Six Columns', 'La maison aux pignons': 'Gable House', 'Hôtel Belle Cyprière': 'Belle Cyprière Hotel', 'La piscine': 'Hotel Pool', 'La maison à la dentelle rose': 'Pink Lace House', 'La maison au paon': 'Peacock House', 'La maison de brique': 'Brick House', 'La villa au belvédère': 'Belvedere Villa', 'La maison au double perron': 'Double Stair House', 'Le jardin des Camélias': 'Camellia Gardens', 'Arrêt du tramway': 'Car Stop', 'Le bal sous les chênes': 'Ball Under the Oaks'}     # out/bayou/ue pas encore réexporté
    for q in G["lieux"]:
        q = dict(q, nom=ANCIENS.get(q["nom"], q["nom"]))
        ident, ic, ray = icones.get(q["nom"], (q["nom"], "maison", 8))
        ident = q.get("id", ident)
        x, y = places.get(ident, (q["p"][0], q["p"][1]))
        if str(ident).startswith("m_"):
            y = 16.0 if y > -12 else -38.0
        if ident == "square":
            y = 57.0
        if ident in ("jaune", "galerie", "pignons"):
            y = 54.0
        if ident in ("creole", "neoclassique"):
            y = 12.0
        if ident == "double":
            y = -37.0
        lieu(L, ident, q["nom"], q["texte"], x, y, ic, repere=ident in ("cimetiere", "odalie", "hotel", "piscine", "fonte"),
             zmin=1.0 if ident in ("avenue", "cimetiere", "odalie", "hotel", "piscine") else 1.3)
        if ident == "cimetiere":
            zones.append(dict(nom=q["nom"], rect=[-44, 41, -2, 78]))
        elif ident != "avenue":
            zones.append(dict(nom=q["nom"], x=round(float(q["p"][0]), 2), y=round(float(q["p"][1]), 2), r=ray * .8))
    for i, x in enumerate(G["tram"]["arrets"]):
        lieu(L, f"tram{i}", "Car Stop", "F pour monter quand il est à l'arrêt.", x, -8.1, "tramway", petit=True, repere=i in (1, 2))
        zones.append(dict(nom="Car Stop", x=x, y=-6.0, r=4.5))
    lieu(L, "bal", "Ball Under the Oaks", "Lampions et orchestre, de 18 h 18 à 23 h 30.", 0, -3.2, "musique", zmin=1.3)
    zones += [dict(nom="Oak Avenue", rect=[-215, -24.7, 215, 0], large=True), dict(nom="Rue des Tourterelles", rect=[-212, 30, 212, 42], large=True),
              dict(nom="Rue Prytanée", rect=[-212, -64, 212, -52], large=True), dict(nom="Rue du Magnolia", rect=[-58, -64, -46, 42], large=True),
              dict(nom="Rue des Camélias", rect=[46, -64, 58, 42], large=True), dict(nom="Rue des Lilas", rect=[112, -64, 124, 42], large=True),
              dict(nom="Rue des Myrtes", rect=[-124, -64, -112, 42], large=True)]
    ecrit_json("garden", t, nord=nord, titre="Garden District", quartier="Garden District", ailleurs="Les jardins", noms=noms, lieux=L, zones=zones)


# ================================================================== pictogrammes et fond
def pictogrammes():
    K = 4
    N = 96

    def medaillon(dessin, nom, fond=(233, 214, 172), bord=ENCRE):
        im = Image.new("RGBA", (N * K, N * K), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        S = lambda *v: [x * K for x in v]
        d.ellipse(S(5, 5, 91, 91), fill=fond + (255,), outline=bord + (255,), width=5 * K)
        d.ellipse(S(13, 13, 83, 83), outline=bord + (150,), width=K)
        P = lambda pts: [(x * K, y * K) for x, y in pts]
        dessin(d, S, P)
        im.resize((N, N), Image.LANCZOS).save(OUT / f"i_{nom}.png")

    E, C, R = ENCRE + (255,), (233, 214, 172, 255), ROUGE + (255,)

    def poly(*pts, c=E):
        return lambda d, S, P: d.polygon(P(pts), fill=c)

    def multi(*ops):
        def f(d, S, P):
            for op in ops:
                k = op[0]
                if k == "p":
                    d.polygon(P(op[1]), fill=op[2] if len(op) > 2 else E)
                elif k == "l":
                    d.line(P(op[1]), fill=op[3] if len(op) > 3 else E, width=int(op[2] * K), joint="curve")
                elif k == "r":
                    d.rectangle(S(*op[1]), fill=op[2] if len(op) > 2 else E)
                elif k == "e":
                    d.ellipse(S(*op[1]), fill=op[2] if len(op) > 2 else E)
                elif k == "a":
                    d.arc(S(*op[1]), op[2], op[3], fill=op[5] if len(op) > 5 else E, width=int(op[4] * K))
        return f

    I = {
        "cathedrale": multi(("r", (30, 46, 66, 72)), ("p", [(40, 46), (48, 18), (56, 46)]), ("p", [(26, 46), (32, 28), (38, 46)]), ("p", [(58, 46), (64, 28), (70, 46)]),
                            ("r", (43, 58, 53, 72), C), ("l", [(48, 20), (48, 12)], 3), ("l", [(44, 15), (52, 15)], 3)),
        "place": multi(("p", [(48, 18), (55, 38), (48, 54), (41, 38)]), ("a", (22, 28, 48, 58), 180, 20, 6), ("a", (48, 28, 74, 58), 160, 0, 6), ("r", (32, 56, 64, 63)),
                       ("p", [(42, 63), (54, 63), (48, 76)])),
        "maison": multi(("p", [(20, 46), (48, 22), (76, 46)]), ("r", (27, 45, 69, 72)), ("r", (43, 55, 53, 72), C), ("r", (31, 52, 39, 60), C), ("r", (57, 52, 65, 60), C)),
        "cafe": multi(("p", [(28, 40), (66, 40), (60, 66), (34, 66)]), ("a", (58, 42, 76, 58), -90, 90, 5), ("l", [(24, 71), (70, 71)], 5), ("l", [(40, 33), (44, 27), (40, 21)], 4),
                      ("l", [(52, 33), (56, 27), (52, 21)], 4)),
        "verre": multi(("p", [(30, 26), (66, 26), (48, 50)]), ("l", [(48, 48), (48, 70)], 5), ("l", [(36, 72), (60, 72)], 5)),
        "gateau": multi(("p", [(26, 52), (70, 52), (70, 70), (26, 70)]), ("e", (26, 40, 70, 62)), ("l", [(48, 40), (48, 26)], 4), ("e", (44, 20, 52, 30), R), ("l", [(28, 58), (68, 58)], 3, C)),
        "livre": multi(("p", [(20, 30), (46, 36), (46, 70), (20, 62)]), ("p", [(76, 30), (50, 36), (50, 70), (76, 62)]), ("l", [(26, 40), (40, 44)], 2, C), ("l", [(56, 44), (70, 40)], 2, C)),
        "clef": multi(("e", (22, 30, 46, 54)), ("e", (29, 37, 39, 47), C), ("l", [(44, 46), (72, 66)], 6), ("l", [(64, 61), (58, 70)], 5), ("l", [(72, 66), (66, 75)], 5)),
        "musique": multi(("e", (24, 58, 42, 72)), ("e", (52, 52, 70, 66)), ("l", [(40, 64), (40, 28)], 4), ("l", [(68, 58), (68, 22)], 4), ("p", [(39, 28), (70, 20), (70, 30), (39, 38)])),
        "hotel": multi(("r", (24, 30, 72, 74)), ("p", [(22, 30), (48, 18), (74, 30)]), *[("r", (x, y, x + 8, y + 9), C) for x in (30, 44, 58) for y in (37, 51)], ("r", (43, 63, 53, 74), C)),
        "piscine": multi(("l", [(22, 52), (31, 46), (40, 52), (49, 46), (58, 52), (67, 46), (74, 50)], 5), ("l", [(22, 66), (31, 60), (40, 66), (49, 60), (58, 66), (67, 60), (74, 64)], 5),
                         ("l", [(38, 46), (38, 24), (46, 22)], 4), ("l", [(56, 48), (56, 24), (64, 22)], 4), ("l", [(38, 32), (56, 32)], 4)),
        "cimetiere": multi(("p", [(32, 74), (32, 40), (48, 26), (64, 40), (64, 74)]), ("l", [(48, 40), (48, 66)], 6, C), ("l", [(39, 49), (57, 49)], 6, C), ("l", [(24, 75), (72, 75)], 4),
                           ("l", [(48, 26), (48, 14)], 3), ("l", [(43, 19), (53, 19)], 3)),
        "chapelle": multi(("r", (32, 46, 64, 74)), ("p", [(28, 48), (48, 30), (68, 48)]), ("l", [(48, 32), (48, 14)], 4), ("l", [(41, 20), (55, 20)], 4), ("e", (42, 50, 54, 62), C),
                          ("r", (44, 64, 52, 74), C)),
        "tramway": multi(("r", (26, 30, 70, 66)), ("p", [(28, 30), (34, 24), (62, 24), (68, 30)]), *[("r", (x, 36, x + 9, 50), C) for x in (30, 43.5, 57)], ("l", [(48, 24), (60, 13)], 3),
                         ("e", (30, 63, 42, 75)), ("e", (54, 63, 66, 75)), ("l", [(20, 76), (76, 76)], 3)),
        "barque": multi(("p", [(18, 52), (78, 52), (66, 68), (30, 68)]), ("l", [(56, 52), (40, 20)], 4), ("l", [(22, 74), (34, 71), (46, 74), (58, 71), (72, 74)], 3)),
        "ancre": multi(("e", (41, 16, 55, 30)), ("e", (45, 20, 51, 26), C), ("l", [(48, 28), (48, 72)], 6), ("l", [(34, 38), (62, 38)], 5), ("a", (24, 30, 72, 76), 15, 165, 6),
                       ("p", [(20, 54), (32, 56), (24, 66)]), ("p", [(76, 54), (64, 56), (72, 66)])),
        "village": multi(("p", [(16, 44), (32, 30), (48, 44)]), ("r", (20, 43, 44, 58)), ("p", [(46, 40), (62, 26), (80, 40)]), ("r", (50, 39, 76, 58)),
                         *[("l", [(x, 58), (x, 70)], 3) for x in (23, 41, 53, 73)], ("l", [(16, 74), (30, 70), (44, 74), (58, 70), (72, 74), (80, 72)], 3)),
        "pont": multi(("a", (18, 36, 78, 96), 190, 350, 9), ("l", [(20, 46), (48, 30), (76, 46)], 3), *[("l", [(x, y), (x, y + 12)], 3) for x, y in ((28, 41), (38, 36), (48, 31), (58, 36), (68, 41))],
                      ("l", [(24, 76), (36, 72), (48, 76), (60, 72), (72, 76)], 3)),
        "arbre": multi(("e", (22, 24, 52, 54)), ("e", (42, 18, 74, 50)), ("e", (34, 32, 66, 60)), ("p", [(44, 50), (52, 50), (56, 76), (40, 76)])),
        "ruine": multi(("p", [(20, 74), (20, 34), (28, 38), (32, 28), (38, 44), (38, 74)]), ("p", [(38, 74), (38, 56), (50, 52), (56, 62), (60, 58), (60, 74)]),
                       ("p", [(62, 74), (64, 22), (72, 22), (74, 74)]), ("r", (25, 48, 32, 58), C), ("l", [(16, 75), (80, 75)], 4)),
        "cypres": multi(("p", [(48, 14), (62, 40), (54, 40), (68, 60), (28, 60), (42, 40), (34, 40)]), ("p", [(44, 60), (52, 60), (60, 76), (36, 76)])),
        "lotus": multi(("p", [(48, 22), (57, 42), (48, 62), (39, 42)]), ("p", [(24, 36), (44, 46), (47, 64), (30, 56)]), ("p", [(72, 36), (52, 46), (49, 64), (66, 56)]),
                       ("a", (22, 46, 74, 74), 0, 180, 5)),
        "heron": multi(("e", (30, 40, 62, 58)), ("l", [(56, 44), (64, 34), (56, 27), (60, 20)], 5), ("e", (55, 14, 66, 24)), ("p", [(64, 17), (80, 21), (64, 22)]), ("p", [(32, 46), (18, 56), (36, 56)]),
                       ("l", [(42, 56), (40, 76)], 3), ("l", [(52, 56), (54, 76)], 3)),
        "epave": multi(("p", [(16, 52), (78, 40), (70, 66), (28, 70)]), ("l", [(40, 48), (34, 18)], 5), ("l", [(58, 45), (62, 24)], 5), ("e", (52, 50, 72, 70), C), ("e", (55, 53, 69, 67)),
                       ("l", [(18, 76), (32, 72), (46, 76), (60, 72), (76, 76)], 3)),
        "cabane": multi(("p", [(22, 42), (50, 24), (76, 40)]), ("r", (28, 41, 70, 60)), ("r", (44, 46, 54, 60), C), *[("l", [(x, 60), (x, 74)], 4) for x in (32, 48, 66)],
                        ("l", [(20, 75), (34, 71), (48, 75), (62, 71), (76, 75)], 3)),
        "luciole": multi(("e", (40, 40, 56, 64)), ("e", (43, 30, 53, 42)), ("p", [(42, 46), (22, 34), (38, 56)]), ("p", [(54, 46), (74, 34), (58, 56)]),
                         *[("l", [(x0, y0), (x1, y1)], 3, R) for x0, y0, x1, y1 in ((48, 68, 48, 78), (36, 64, 29, 72), (60, 64, 67, 72))]),
        "tambour": multi(("p", [(30, 34), (66, 34), (60, 74), (36, 74)]), ("e", (30, 25, 66, 43)), ("e", (35, 29, 61, 39), C), ("l", [(32, 40), (42, 72), (52, 42), (60, 70)], 3, C)),
    }
    for nom, f in I.items():
        medaillon(f, nom)
    medaillon(multi(("p", [(48, 16), (57, 40), (80, 48), (57, 56), (48, 80), (39, 56), (16, 48), (39, 40)], (246, 228, 188, 255))), "repere", fond=ROUGE)
    # flèche du joueur (vers le haut) et cône du regard
    im = Image.new("RGBA", (96 * K, 96 * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    P = lambda pts: [(x * K, y * K) for x, y in pts]
    d.polygon(P([(48, 4), (84, 86), (48, 68), (12, 86)]), fill=(244, 228, 190, 255))
    d.polygon(P([(48, 14), (75, 77), (48, 62), (21, 77)]), fill=(158, 40, 24, 255))
    d.line(P([(48, 4), (84, 86), (48, 68), (12, 86), (48, 4)]), fill=E, width=3 * K, joint="curve")
    im.resize((96, 96), Image.LANCZOS).save(OUT / "i_joueur.png")
    n = 256
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    dx, dy = x - n / 2, y - n / 2
    ang = np.abs(np.degrees(np.arctan2(dx, -dy)))
    ray = np.hypot(dx, dy) / (n / 2)
    a = np.clip((32 - ang) / 5, 0, 1) * np.clip(1 - ray, 0, 1) * 170
    cone = np.zeros((n, n, 4), np.uint8)
    cone[..., :3] = (150, 70, 30)
    cone[..., 3] = a.astype(np.uint8)
    Image.fromarray(cone, "RGBA").save(OUT / "i_cone.png")
    # ombre douce de la boussole et du nom du lieu
    a = np.clip(1 - np.hypot(dx / (n / 2), dy / (n / 2)), 0, 1) ** 1.3 * 255
    om = np.zeros((n, n, 4), np.uint8)
    om[..., 3] = a.astype(np.uint8)
    Image.fromarray(om, "RGBA").save(OUT / "i_ombre.png")
    fond = parchemin(1920, 1080, 41)
    d = ImageDraw.Draw(fond, "RGBA")
    d.rectangle([14, 14, 1905, 1065], outline=ENCRE + (230,), width=4)
    d.rectangle([24, 24, 1895, 1055], outline=ENCRE + (150,), width=1)
    fond.save(OUT / "fond.png", optimize=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    choix = sys.argv[1:] or ["picto", "ville", "bayou", "garden"]
    for n in choix:
        {"picto": pictogrammes, "ville": ville, "bayou": bayou, "garden": garden}[n]()
        print("[carte]", n, "écrit", flush=True)
