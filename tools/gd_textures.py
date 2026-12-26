"""Textures dessinées du Garden District (M38) : papiers peints à motifs inventés, parquet à joints, tableaux, pelouse.

    python tools/gd_textures.py            # écrit out/bayou/ue/textures_gd/<nom>/diff.png (et nor.png, rough.png)

Aucune image extérieure, sauf la photo d'herbe d'assets/textures pour la pelouse. Tirages à graine fixe. À lancer avant gd_export.py."""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "out" / "bayou" / "ue" / "textures_gd"
T = 1024


def bruit(n, echelle, g):
    """Bruit périodique (raccordable) entre -1 et 1 environ : bruit blanc filtré par une gaussienne en fréquence."""
    f = np.fft.fftfreq(n) * n
    k = np.exp(-(f[None, :] ** 2 + f[:, None] ** 2) / (2 * echelle ** 2))
    b = np.real(np.fft.ifft2(np.fft.fft2(g.standard_normal((n, n))) * k))
    return b / (3 * b.std() + 1e-9)


def ecrit(nom, C, H=None, rug=None, force=2.):
    d = SORTIE / nom
    d.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(C, 0, 255).astype(np.uint8)).save(d / "diff.png")
    if H is not None:
        dx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * force
        dy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * force
        N = np.dstack([-dx, -dy, np.ones_like(H)])                 # convention DirectX : vert vers le bas de l'image
        N /= np.linalg.norm(N, axis=2, keepdims=True)
        Image.fromarray(((N * .5 + .5) * 255).astype(np.uint8)).save(d / "nor.png")
    if rug is not None:
        Image.fromarray(np.clip(rug * 255, 0, 255).astype(np.uint8), "L").convert("RGB").save(d / "rough.png")


def motif(dessine, pas):
    """Masque raccordable d'un motif répété en quinconce : `dessine(d, cx, cy, p)` trace un fleuron de demi-pas p."""
    S = 3
    im = Image.new("L", (T * S, T * S), 0)
    d = ImageDraw.Draw(im)
    p = T * S / pas
    for i in range(-1, pas + 1):
        for j in range(-1, pas + 1):
            for dx, dy in ((0, 0), (.5, .5)):
                dessine(d, (i + dx) * p, (j + dy) * p, p / 2)
    return np.asarray(im.resize((T, T), Image.LANCZOS), np.float32) / 255


def feuille(d, x, y, a, l, w, v=255):
    """Feuille en amande partant de (x, y) dans la direction a."""
    c, s = np.cos(a), np.sin(a)
    u = np.linspace(0, 1, 12)
    bord = w * np.sin(np.pi * u)
    P = [(x + l * t * c - b * s, y + l * t * s + b * c) for t, b in zip(u, bord)] + [(x + l * t * c + b * s, y + l * t * s - b * c) for t, b in zip(u[::-1], bord[::-1])]
    d.polygon(P, fill=v)


def damas(d, x, y, p):
    for a, l, w in ((-np.pi / 2, .82, .17), (np.pi / 2, .55, .14), (-.5, .55, .12), (np.pi + .5, .55, .12), (.75, .48, .10), (np.pi - .75, .48, .10), (-1.15, .66, .09), (np.pi + 1.15, .66, .09)):
        feuille(d, x, y, a, l * p, w * p)
    d.ellipse([x - .11 * p, y - .11 * p, x + .11 * p, y + .11 * p], fill=0)
    d.ellipse([x - .06 * p, y - .06 * p, x + .06 * p, y + .06 * p], fill=255)
    for dx in (-.62, .62):
        d.ellipse([x + (dx - .05) * p, y + .45 * p, x + (dx + .05) * p, y + .55 * p], fill=255)


def fleurettes(d, x, y, p):
    for k in range(5):
        a = k * 2 * np.pi / 5 - np.pi / 2
        d.ellipse([x + (.24 * np.cos(a) - .15) * p, y + (.24 * np.sin(a) - .15) * p, x + (.24 * np.cos(a) + .15) * p, y + (.24 * np.sin(a) + .15) * p], fill=255)
    d.ellipse([x - .10 * p, y - .10 * p, x + .10 * p, y + .10 * p], fill=90)
    for a in (.6, 2.5, 4.2):
        feuille(d, x + .35 * p * np.cos(a), y + .35 * p * np.sin(a), a, .42 * p, .10 * p, 170)


def treillis(d, x, y, p):
    l = max(2, int(p * .05))
    d.line([(x, y - p), (x + p, y), (x, y + p), (x - p, y), (x, y - p)], fill=150, width=l)
    for a in range(4):
        feuille(d, x, y, a * np.pi / 2, .32 * p, .09 * p)


def papier(nom, fond, encre, dessine, pas, g, raies=None, liseré=None):
    x = np.linspace(0, 1, T, endpoint=False)
    C = np.ones((T, T, 3)) * np.array(fond, float)
    if raies:
        n, large, teinte = raies
        ph = (x * n) % 1.
        C[:, (ph < large)] = teinte
        if liseré:
            C[:, ((ph > large + .04) & (ph < large + .07)) | ((ph > .93) & (ph < .96))] = liseré
    if dessine:
        m = motif(dessine, pas)[..., None]
        C = C * (1 - m) + np.array(encre, float) * m
    grain = bruit(T, 260, g)
    C *= (1 + .035 * grain + .045 * bruit(T, 3, g))[..., None]                   # grain du papier et de l'enduit, teinte inégale
    C[:, :3] *= .93                                                                # raccord des lés
    ecrit(nom, C, grain * .6 + bruit(T, 40, g) * .5, np.full((T, T), .82), .6)


def parquet(g):
    """Lames droites de 10 cm sur 2 m de côté : longueurs inégales, fil du bois, joints sombres en creux."""
    px = T / 2.
    lame = int(round(T / 20))
    C, H, R = np.zeros((T, T, 3)), np.ones((T, T)), np.zeros((T, T))
    fil = np.asarray(Image.fromarray((bruit(T, 90, g) * 60 + 128).clip(0, 255).astype(np.uint8)).resize((T // 8, T)).resize((T, T), Image.BICUBIC), np.float32) / 255 - .5
    fil2 = bruit(T, 30, g)
    for k in range(20):
        y0, y1 = k * lame, T if k == 19 else (k + 1) * lame
        x = int(g.uniform(0, T))
        fin = x + T
        while x < fin:
            L = min(int(g.uniform(.45, 1.25) * px), fin - x)
            if fin - x - L < .25 * px:
                L = fin - x
            cols = np.arange(x, x + L) % T
            ton = np.array((118, 72, 40)) * g.uniform(.72, 1.22) * np.array((1., g.uniform(.95, 1.05), g.uniform(.9, 1.1)))
            dec = int(g.uniform(0, T))
            C[y0:y1, cols] = ton * (1 + .55 * np.roll(fil, dec, 1)[y0:y1, cols] + .06 * fil2[y0:y1, cols])[..., None]
            R[y0:y1, cols] = g.uniform(.34, .46)
            C[y0:y1, cols[:3]] *= .35
            H[y0:y1, cols[:3]] = 0
            x += L
        C[y0:y0 + 3] *= .34
        H[y0:y0 + 3] = 0
    R[H == 0] = .8
    ecrit("gd_parquet", C, H + .04 * fil, R, 1.5)


def tableau(nom, g, ciel, horizon, terre, arbre):
    """Paysage peint inventé (ciel, lointains, bayou, arbres), touche épaisse."""
    W, Hh = 512, 384
    im = Image.new("RGB", (W, Hh))
    d = ImageDraw.Draw(im)
    for y in range(Hh):
        t = min(1., y / (Hh * .58))
        d.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(ciel, horizon)))
    for k, (base, ton) in enumerate(((.55, .8), (.62, .65), (.72, 1.))):
        x = -20
        P = [(0, Hh)]
        while x < W + 20:
            P.append((x, Hh * base + g.uniform(-12, 12) - (10 if k < 2 else 0)))
            x += g.uniform(14, 40)
        P += [(W, Hh)]
        d.polygon(P, fill=tuple(int(c * ton + h * (1 - ton)) for c, h in zip(terre, horizon)))
    d.ellipse([W * .25, Hh * .74, W * .8, Hh * .88], fill=tuple(int(c * .75) for c in horizon))
    for x0 in (g.uniform(.06, .2), g.uniform(.78, .94)):
        d.line([(W * x0, Hh * .85), (W * x0 + g.uniform(-14, 14), Hh * .3)], fill=(48, 32, 20), width=9)
        for _ in range(420):
            cx, cy = W * x0 + g.normal(0, 34), Hh * .32 + g.normal(0, 30)
            r = g.uniform(3, 9)
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=tuple(int(c * g.uniform(.6, 1.35)) for c in arbre))
    C = np.asarray(im.filter(ImageFilter.ModeFilter(5)), np.float32)
    b = np.asarray(Image.fromarray((bruit(512, 90, g) * 70 + 128).clip(0, 255).astype(np.uint8)).crop((0, 0, W, Hh)), np.float32) / 255 - .5
    ecrit(nom, C * (1 + .25 * b)[..., None] * .9)


def pelouse(g):
    """Gazon sur 4 m : la photo d'herbe répétée, et par-dessus des plages jaunies, des touffes sombres et un peu de terre."""
    n = 2048
    p = RACINE / "assets" / "textures" / "leafy_grass" / "diff.jpg"
    if p.exists():
        a = np.asarray(Image.open(p).convert("RGB").resize((n // 3 + 1,) * 2, Image.LANCZOS), np.float32)
        C = np.tile(a, (3, 3, 1))[:n, :n]
    else:
        C = np.ones((n, n, 3)) * np.array((80, 110, 45.)) * (1 + .3 * bruit(n, 300, g))[..., None]
    moy = C.mean((0, 1))
    C = C / moy * np.array((100, 118, 62.))
    large, moyen, fin = bruit(n, 4, g), bruit(n, 16, g), bruit(n, 70, g)
    sec = np.clip(large * 1.4 + moyen * .7, 0, 1)[..., None]
    C = C * (1 - .55 * sec) + C * np.array((1.35, 1.12, .7)) * .55 * sec
    dru = np.clip(-large * 1.2 + moyen, 0, 1)[..., None]
    C *= 1 - .32 * dru
    nu = np.clip((moyen + fin - .95) * 2.5, 0, 1)[..., None]
    C = C * (1 - nu) + np.array((112, 92, 66.)) * (1 + .2 * fin)[..., None] * nu
    C *= (1 + .10 * fin)[..., None]
    ecrit("gd_pelouse_tex", C, bruit(n, 200, g) + .6 * fin, np.full((n, n), .9), 1.2)


def miroir(g):
    """Glace des miroirs d'assets/interieurs (ornate_mirror_01, CC0) : la photo la peint presque blanche, et elle sortait en aplat ; ici un reflet sombre."""
    p = next(iter((RACINE / "assets" / "interieurs" / "models" / "ornate_mirror_01" / "textures").glob("*diff*")), None)
    if not p:
        return
    C = np.asarray(Image.open(p).convert("RGB"), np.float32).copy()
    n = C.shape[0]
    glace = (C.min(axis=2) > 185) & (C.max(axis=2) - C.min(axis=2) < 18)
    y = np.linspace(0, 1, n)[:, None, None]
    reflet = np.array((62, 70, 78.)) * (1 - y) + np.array((96, 76, 58.)) * y
    reflet = reflet * (1 + .35 * bruit(1024, 4, g)[..., None].repeat(1, 2))[:n, :n] if n <= 1024 else reflet * np.ones((n, n, 1))
    C[glace] = reflet[glace]
    ecrit("gd_miroir_tex", C)


def main():
    g = np.random.default_rng(38)
    papier("gd_papier_hall", (206, 188, 148), (178, 150, 100), treillis, 7, g)
    papier("gd_papier_salon", (112, 134, 112), (168, 176, 138), damas, 4, g)
    papier("gd_papier_manger", (128, 46, 36), (172, 92, 58), damas, 3, g)
    papier("gd_papier_chambre", (146, 163, 182), (222, 218, 204), fleurettes, 6, g, raies=(12, .5, (136, 154, 176)))
    papier("gd_papier_bureau", (158, 122, 72), (196, 164, 100), fleurettes, 9, g, raies=(8, .42, (140, 104, 60)), liseré=(190, 156, 96))
    papier("gd_papier_hotel", (198, 190, 168), (164, 148, 112), None, 1, g, raies=(10, .45, (172, 166, 144)), liseré=(150, 122, 74))
    # manoirs de l'agrandissement
    papier("gd_papier_nuit", (30, 40, 60), (58, 66, 78), damas, 5, np.random.default_rng(41))
    papier("gd_papier_rose", (196, 150, 144), (232, 208, 196), fleurettes, 7, np.random.default_rng(42), raies=(10, .4, (184, 136, 132)))
    papier("gd_papier_ivoire", (214, 200, 164), (184, 148, 84), damas, 4, np.random.default_rng(43), liseré=(190, 160, 96))
    papier("gd_papier_sauge", (120, 138, 112), (190, 190, 160), treillis, 9, np.random.default_rng(44), raies=(9, .5, (108, 126, 102)))
    papier("gd_papier_paon", (26, 74, 78), (150, 128, 72), damas, 4, np.random.default_rng(45))
    parquet(g)
    tableau("gd_toile_a", g, (116, 146, 172), (226, 204, 170), (92, 108, 64), (52, 74, 36))
    tableau("gd_toile_b", g, (84, 78, 110), (232, 150, 92), (70, 66, 52), (44, 46, 30))
    tableau("gd_toile_c", g, (170, 188, 196), (214, 216, 200), (120, 132, 92), (76, 96, 58))
    pelouse(g)
    miroir(g)
    print("[gd] textures :", len(list(SORTIE.iterdir())), "dans", SORTIE)


if __name__ == "__main__":
    main()
