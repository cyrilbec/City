"""Dessine l'habillage du menu principal et de l'écran de chargement (greffon VCMenu) : tout est tracé ici, rien n'est téléchargé.

    python tools/habillage_menu.py [--fond capture.png]
    python tools/habillage_menu.py --titre          # le titre seul

Écrit unreal/VieuxCarre/Data/menu/ : frise.png (fonte de galerie, se répète en largeur), fleur.png (fleur de lys en laiton), filet.png, titre.png,
halo.png (lueur de lanterne), voile.png (dégradé), fond.png (capture du jeu, fond du chargement). Titres : Palatino de Windows, rendue en image (la police n'est pas copiée)."""
import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "unreal" / "VieuxCarre" / "Data" / "menu"
FOND = ROOT / "out/vieux_carre/unreal/perf/lot2_d/jackson_nuit.png"
K = 4                                   # suréchantillonnage


def bezier(p0, p1, p2, p3, n=60):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2, p3 = map(np.array, (p0, p1, p2, p3))
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


class Trait:
    """Masque où l'on pose des traits d'épaisseur variable (fonte)."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.im = Image.new("L", (w * K, h * K), 0)
        self.d = ImageDraw.Draw(self.im)

    def pose(self, pts, e0, e1=None):
        e1 = e0 if e1 is None else e1
        pts = np.asarray(pts, float)
        long = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
        s = np.arange(0, long[-1], 0.35)
        for a, x, y in zip(s / max(long[-1], 1e-6), np.interp(s, long, pts[:, 0]), np.interp(s, long, pts[:, 1])):
            r = (e0 + (e1 - e0) * a) / 2
            self.d.ellipse([(x - r) * K, (y - r) * K, (x + r) * K, (y + r) * K], fill=255)

    def volute(self, cx, cy, r, a0, tours, sens, e0, e1, boule=0.0):
        t = np.linspace(0, 1, 160)
        a = math.radians(a0) + sens * t * tours * 2 * math.pi
        ray = r * (1 - 0.86 * t ** 0.85)
        p = np.c_[cx + ray * np.cos(a), cy + ray * np.sin(a)]
        self.pose(p, e0, e1)
        if boule:
            self.rond(p[-1], boule)
        return p

    def rond(self, c, r, trou=0.0):
        self.d.ellipse([(c[0] - r) * K, (c[1] - r) * K, (c[0] + r) * K, (c[1] + r) * K], fill=255)
        if trou:
            self.d.ellipse([(c[0] - trou) * K, (c[1] - trou) * K, (c[0] + trou) * K, (c[1] + trou) * K], fill=0)

    def plein(self, pts):
        self.d.polygon([(x * K, y * K) for x, y in pts], fill=255)

    def barre(self, y0, y1):
        self.d.rectangle([0, y0 * K, self.w * K, y1 * K - 1], fill=255)

    def masque(self, z=1):
        return self.im.resize((self.w * z, self.h * z), Image.LANCZOS)


def fleur(t, cx, cy, h):
    """Fleur de lys centrée, hauteur h."""
    u = h / 200

    def P(x, y, s=1):
        return (cx + s * x * u, cy + y * u)
    g = np.vstack([bezier((0, -100), (-10, -78), (-30, -56), (-30, -28)), bezier((-30, -28), (-30, -4), (-16, 8), (-12, 26))])
    t.plein([P(x, y) for x, y in g] + [P(x, y, -1) for x, y in g[::-1]])
    for s in (1, -1):
        dehors = np.vstack([bezier((-14, 26), (-20, -8), (-44, -58), (-78, -44)), bezier((-78, -44), (-106, -32), (-100, 16), (-66, 14)), bezier((-66, 14), (-52, 12), (-50, -4), (-60, -10))])
        dedans = np.vstack([bezier((-60, -10), (-66, 2), (-84, -2), (-80, -18)), bezier((-80, -18), (-74, -38), (-44, -18), (-38, 26))])
        t.plein([P(x, y, s) for x, y in np.vstack([dehors, dedans])])
        queue = np.vstack([bezier((-14, 42), (-18, 66), (-38, 66), (-50, 56)), bezier((-50, 56), (-46, 82), (-14, 84), (-5, 44))])
        t.plein([P(x, y, s) for x, y in queue])
    c = np.vstack([bezier((-9, 42), (-12, 66), (-6, 84), (0, 100)), bezier((0, 100), (6, 84), (12, 66), (9, 42))])
    t.plein([P(x, y) for x, y in c])
    t.d.rounded_rectangle([(cx - 46 * u) * K, (cy + 28 * u) * K, (cx + 46 * u) * K, (cy + 41 * u) * K], radius=6 * u * K, fill=255)


def relief(m, bas, haut, force=1.0, flou=1.6):
    """Colorie un masque en métal : dégradé vertical et arête éclairée d'en haut à gauche."""
    a = np.asarray(m, float) / 255
    h = np.asarray(m.filter(ImageFilter.GaussianBlur(flou)), float) / 255
    gy, gx = np.gradient(h)
    l = np.clip(0.5 + force * (gx * 1.3 + gy * 2.0) * flou, 0, 1)[..., None]
    c = np.array(bas) * (1 - l) + np.array(haut) * l
    return Image.fromarray(np.dstack([np.clip(c, 0, 255), a * 255]).astype("uint8"), "RGBA")


def frise():
    w, h = 320, 190
    t = Trait(w, h)
    t.barre(0, 9); t.barre(15, 18); t.barre(118, 121); t.barre(125, 130)
    for x in range(0, w, 16):
        t.rond((x + 8, 12), 2.6)
        t.rond((x + 8, 123), 1.6)
    c = w / 2
    for s in (1, -1):                                   # rinceaux en coeur, symétriques
        X = lambda x: c + s * x
        t.pose(bezier((X(0), 114), (X(24), 96), (X(20), 52), (X(50), 34)), 5.5, 4.5)
        t.volute(X(54), 56, 24, -98 if s > 0 else -82, 1.25, s, 4.8, 2.4, 4.4)
        t.pose(bezier((X(30), 74), (X(60), 98), (X(96), 104), (X(124), 78)), 3.4, 4.2)
        t.volute(X(106), 74, 20, 20 if s > 0 else 160, 1.2, -s, 4.2, 2.2, 3.8)
        t.pose(bezier((X(160), 20), (X(150), 44), (X(136), 40), (X(126), 30)), 3.0, 4.0)
        t.volute(X(128), 38, 11, -90, 1.0, -s, 3.2, 2.0, 2.8)
        t.pose(bezier((X(160), 116), (X(152), 100), (X(140), 104), (X(134), 96)), 4.0, 2.4)
        for k, (fx, fy, a) in enumerate(((70, 98, -30), (88, 40, 35), (28, 30, -10))):   # feuilles
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            f = np.vstack([bezier((0, -11), (8, -4), (6, 6), (0, 11), 20), bezier((0, 11), (-6, 6), (-8, -4), (0, -11), 20)])
            t.plein([(X(fx + x * ca - y * sa), fy + x * sa + y * ca) for x, y in f])
        # lambrequin pendu : arceau, volute et goutte
        t.pose(bezier((X(160), 130), (X(150), 166), (X(96), 170), (X(80), 130)), 4.0, 4.0)
        t.pose(bezier((X(80), 130), (X(70), 166), (X(16), 170), (X(0), 130)), 4.0, 4.0)
        t.volute(X(120), 142, 10, 90, 1.0, s, 2.8, 1.8, 2.4)
        t.volute(X(40), 142, 10, 90, 1.0, s, 2.8, 1.8, 2.4)
        t.rond((X(80), 146), 3.4); t.pose([(X(80), 130), (X(80), 150)], 2.4); t.plein([(X(76), 150), (X(84), 150), (X(80), 164)])
    t.pose([(0, 18), (0, 130)], 6); t.pose([(w, 18), (w, 130)], 6)
    t.rond((0, 68), 9, 4); t.rond((w, 68), 9, 4)
    for x in (0, c, w):
        t.pose([(x, 130), (x, 158)], 3.0); t.rond((x, 160), 5); t.plein([(x - 5, 163), (x + 5, 163), (x, 184)])
    fleur(t, c, 64, 70)
    relief(t.masque(2), (7, 13, 11), (66, 92, 78), 1.0, 2.0).save(OUT / "frise.png")


def filet():
    w, h = 900, 56
    t = Trait(w, h)
    c = w / 2
    for s in (1, -1):
        t.pose([(c + s * 60, h / 2), (c + s * 440, h / 2)], 4.4, 1.6)
        t.volute(c + s * 58, h / 2 - 9, 11, 90, 1.1, -s, 2.6, 1.6, 2.4)
        t.volute(c + s * 84, h / 2 + 7, 8, -90, 1.0, s, 2.2, 1.4, 2.0)
        t.plein([(c + s * 128, h / 2 - 5), (c + s * 136, h / 2), (c + s * 128, h / 2 + 5), (c + s * 120, h / 2)])
    fleur(t, c, h / 2, 50)
    relief(t.masque(2), (150, 108, 52), (247, 218, 150), 1.0, 1.6).save(OUT / "filet.png")


def texte(nom, lignes, larg, haut):
    m = Image.new("L", (larg, haut), 0)
    d = ImageDraw.Draw(m)
    x = 14
    for s, police, taille, y, esp in lignes:          # y à None : à la suite, sur la même ligne
        f = ImageFont.truetype(f"C:/Windows/Fonts/{police}", taille)
        if y is not None:
            x, y0 = 14, y
        for ch in s:
            d.text((x, y0), ch, font=f, fill=255)
            x += d.textlength(ch, font=f) + esp
    clair = np.linspace(0, 1, haut)[:, None, None]
    c = relief(m, (196, 148, 78), (255, 236, 186), 0.9, 1.2)
    o = Image.new("RGBA", (larg, haut), (0, 0, 0, 0))
    ombre = Image.new("RGBA", (larg, haut), (4, 8, 10, 0)); ombre.putalpha(m.filter(ImageFilter.GaussianBlur(9)).point(lambda v: min(255, int(v * 1.5))))
    o.alpha_composite(ombre, (0, 0)); o.alpha_composite(c)
    o.save(OUT / nom)


def titre():
    texte("titre.png", [("Deep ", "pala.ttf", 208, 62, 2), ("South", "palai.ttf", 208, None, 2)], 1120, 340)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--fond", type=Path, default=FOND); ap.add_argument("--titre", action="store_true"); a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.titre:
        return titre()
    frise(); filet()
    t = Trait(256, 256); fleur(t, 128, 128, 236)
    relief(t.masque(), (146, 102, 46), (252, 224, 160), 1.0, 2.2).save(OUT / "fleur.png")
    titre()
    y, x = np.mgrid[-1:1:256j, -1:1:256j]
    r = np.clip(1 - np.hypot(x, y), 0, 1) ** 2.2
    Image.fromarray(np.dstack([np.full_like(r, 255), np.full_like(r, 190), np.full_like(r, 104), r * 255]).astype("uint8"), "RGBA").save(OUT / "halo.png")
    v = np.linspace(1, 0, 512) ** 1.4 * 255                                  # voile sombre à gauche, transparent à droite
    Image.fromarray(np.dstack([np.full((4, 512), 6), np.full((4, 512), 12), np.full((4, 512), 14), np.tile(v, (4, 1))]).astype("uint8"), "RGBA").save(OUT / "voile.png")
    if a.fond.exists():
        f = Image.open(a.fond).convert("RGB"); f = f.resize((2560, round(2560 * f.height / f.width)), Image.LANCZOS); f.save(OUT / "fond.png")
    for f in sorted(OUT.glob("*.png")):
        print(f.name, Image.open(f).size, f.stat().st_size // 1024, "Ko")


if __name__ == "__main__":
    main()
