"""Documents à plat des images dures (billet mouillé, registre du fournisseur) : python tools/dur_images.py [noms…]
Objets de jeu fictifs ; polices du système. Les images rendues en 3D sont faites par blender/dur/images.py."""
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HIST = Path(__file__).resolve().parents[1] / "unreal" / "VieuxCarre" / "Data" / "histoires"
F = "C:/Windows/Fonts/"
VOULUS = sys.argv[1:]            # noms à écrire (aucun : tous) ; tout est calculé, pour que le tirage reste le même
rng = np.random.default_rng(7)


def police(nom, t):
    return ImageFont.truetype(F + nom, t)


def bruit(w, h, echelle):
    a = rng.random((int(h / echelle) + 2, int(w / echelle) + 2))
    return np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), float) / 255


def fbm(w, h, echelle, n=4):
    r, a, t = 0, 1, 0
    for i in range(n):
        r = r + a * bruit(w, h, max(1, echelle / 2 ** i))
        t += a
        a *= .55
    return r / t


def melange(a, couleur, k):
    k = np.clip(k, 0, 1)[..., None]
    return a * (1 - k) + np.array(couleur, float) * k


def tache_sang(a, cx, cy, r, graine):
    h, w = a.shape[:2]
    y, x = np.mgrid[0:h, 0:w]
    d = np.hypot(x - cx, y - cy) / r + 1.4 * (fbm(w, h, r * .8) - .5)
    coeur = np.clip((1.0 - d) * 4, 0, 1)
    bord = np.exp(-((d - 1.0) / .07) ** 2)
    a = melange(a, (96, 14, 8), coeur * .85)
    a = melange(a, (52, 6, 4), bord * .8 + coeur * np.clip(fbm(w, h, r * .3) - .5, 0, 1) * 2)
    return a


def empreinte(im, cx, cy, t, angle, couleur=(92, 16, 10), force=215):
    """Un pouce ensanglanté : des crêtes."""
    e = Image.new("L", (t * 2, t * 3), 0)
    d = ImageDraw.Draw(e)
    d.ellipse((t * .45, t * .5, t * 1.55, t * 2.4), fill=force)
    for i in range(14):
        k = i * t * .075
        d.arc((t - k * .7 - 3, t * 1.35 - k - 3, t + k * .7 + 3, t * 1.35 + k + 3), 0, 360, fill=40, width=max(2, t // 26))
    a = np.asarray(e, float) * (.35 + .9 * fbm(t * 2, t * 3, t * .25))
    e = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0)).rotate(angle, expand=True)
    im.paste(Image.new("RGB", e.size, couleur), (cx - e.width // 2, cy - e.height // 2), e)


def fond_table(w, h):
    bois = Image.open(Path(__file__).resolve().parents[1] / "assets" / "textures" / "dark_wood" / "diff.jpg").convert("RGB").resize((w, w))
    a = np.asarray(bois, float)[:h] * .55
    y, x = np.mgrid[0:h, 0:w]
    v = np.clip(1.25 - np.hypot((x - w * .36) / w, (y - h * .38) / h) * 1.5, .25, 1.15)
    return a * v[..., None] * (1.08, .92, .72)


def poser(fond, feuille, pos, angle, ombre=26):
    im = Image.fromarray(np.clip(fond, 0, 255).astype(np.uint8))
    f = feuille.convert("RGBA").rotate(angle, expand=True, resample=Image.BICUBIC)
    alpha = f.split()[3]
    o = Image.new("L", (f.width + ombre * 4, f.height + ombre * 4), 0)
    o.paste(alpha, (ombre * 2, ombre * 2))
    o = o.filter(ImageFilter.GaussianBlur(ombre * .6))
    x, y = pos[0] - f.width // 2, pos[1] - f.height // 2
    im.paste(Image.new("RGB", o.size, (0, 0, 0)), (x - ombre, y - ombre // 2), o.point(lambda v: int(v * .7)))
    im.paste(f, (x, y), f)
    return im


def lumiere(im, centre=(.3, .3)):
    a = np.asarray(im, float)
    h, w = a.shape[:2]
    y, x = np.mgrid[0:h, 0:w]
    d = np.hypot(x / w - centre[0], (y / h - centre[1]) * h / w)
    a *= (np.clip(1.22 - d * .95, .28, 1.15))[..., None] * np.array((1.05, .93, .74))
    a += (fbm(w, h, 3, 2) - .5)[..., None] * 14
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def billet():
    """Vingt dollars mouillés, et au crayon : « Pour l'anniversaire ». (Billet de jeu, dessiné.)"""
    w, h = 900, 400
    a = np.tile(np.array((150, 166, 138), float), (h, w, 1))
    a *= (.82 + .36 * fbm(w, h, 40))[..., None]
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    vert = (46, 74, 54)
    for k in (14, 24):
        d.rectangle((k, k, w - k, h - k), outline=vert, width=3)
    for cx, cy in ((95, 85), (w - 95, 85), (95, h - 85), (w - 95, h - 85)):
        d.ellipse((cx - 50, cy - 45, cx + 50, cy + 45), outline=vert, width=3)
        d.text((cx, cy), "20", font=police("timesbd.ttf", 50), fill=vert, anchor="mm")
    for i in range(34):
        d.ellipse((330 - i * 3, 90 - i * 1.6, 570 + i * 3, 310 + i * 1.6), outline=(84, 110, 88), width=1)
    d.text((w // 2, 62), "BANQUE DU BAYOU — BILLET DE JEU", font=police("timesbd.ttf", 26), fill=vert, anchor="mm")
    d.text((w // 2, 205), "VINGT", font=police("timesbd.ttf", 84), fill=(58, 84, 64), anchor="mm")
    d.text((w // 2, 335), "VINGT DOLLARS", font=police("times.ttf", 30), fill=vert, anchor="mm")
    # au crayon, d'une main qui appuie
    cr = Image.new("L", (w, h), 0)
    c = ImageDraw.Draw(cr)
    c.text((200, 128), "Pour l'anniversaire", font=police("Inkfree.ttf", 56), fill=235)
    c.text((430, 250), "— Yvette", font=police("Inkfree.ttf", 56), fill=235)
    cr = Image.fromarray(np.clip(np.asarray(cr, float) * (.55 + .7 * fbm(w, h, 2, 2)), 0, 255).astype(np.uint8))
    im.paste(Image.new("RGB", (w, h), (38, 38, 46)), (0, 0), cr)
    a = np.asarray(im, float)
    mouille = np.clip((fbm(w, h, 130) - .46) * 5, 0, 1)
    a *= (1 - .30 * mouille)[..., None]
    a = tache_sang(a, 850, 385, 95, 2)
    a = tache_sang(a, 60, 250, 55, 3)
    for x in (300, 605):                                       # les plis
        col = np.arange(w)
        a *= (1 + .16 * np.exp(-((col - x) / 4) ** 2) - .22 * np.exp(-((col - x - 7) / 6) ** 2))[None, :, None]
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    empreinte(im, 735, 285, 66, -35, force=235)
    bord = fbm(w, h, 14)
    y, x = np.mgrid[0:h, 0:w]
    dist = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y))
    alpha = np.where(dist + (bord - .5) * 14 > 3, 255, 0)
    alpha[np.hypot(x - 880, y - 10) < 70 + (bord - .5) * 60] = 0        # un coin arraché
    im.putalpha(Image.fromarray(alpha.astype(np.uint8)))
    sortie = lumiere(poser(fond_table(1100, 640), im, (550, 320), 5), (.33, .35))
    f = HIST / "betes_arceneaux" / "images" / "billet.png"
    f.parent.mkdir(parents=True, exist_ok=True)
    if not VOULUS or f.stem in VOULUS:
        sortie.save(f)
    return f


def manuscrit(im, xy, texte, taille, couleur=(54, 24, 92), nom="Inkfree.ttf"):
    """Une ligne écrite à la main : chaque mot un peu de travers."""
    d = ImageDraw.Draw(im)
    fo = police(nom, taille)
    x, y = xy
    r = random.Random(len(texte) * 7 + y)
    for mot in texte.split(" "):
        d.text((x, y + r.uniform(-2.5, 2.5)), mot, font=fo, fill=couleur, stroke_width=0)
        x += d.textlength(mot + " ", font=fo)
    return x


def registre():
    w, h = 1000, 1400
    a = np.tile(np.array((214, 196, 154), float), (h, w, 1)) * (.88 + .22 * fbm(w, h, 220))[..., None]
    a = melange(a, (150, 112, 60), np.clip((fbm(w, h, 90) - .55) * 3, 0, 1) * .5)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for y in range(210, h - 60, 56):
        d.line((60, y, w - 40, y), fill=(128, 140, 158), width=2)
    d.line((132, 40, 132, h - 40), fill=(150, 60, 54), width=3)
    d.line((140, 40, 140, h - 40), fill=(150, 60, 54), width=2)
    encre = (58, 26, 96)
    manuscrit(im, (170, 108), "Livraisons — H. Delacroix, fournisseur", 46, encre)
    d.line((170, 170, 930, 164), fill=encre, width=3)
    lignes = [("27.", ["Femme, la quarantaine.", "Personne à prévenir.        400"], True),
              ("28.", ["Marin. Foie abîmé.          250"], True),
              ("29.", ["Vendeuse de fleurs.", "Bouche cousue, politesse.  400"], True),
              ("30.", ["Vieil homme, deux chiens.  150"], True),
              ("31.", ["E., notre rabatteur.", "À son tour.                 400"], False),
              ("32.", ["Chambre du haut.", "Aucune famille. Vendredi.", "Loyer offert, ne pas effaroucher."], False)]
    y = 222
    for num, textes, barre in lignes:
        manuscrit(im, (58, y), num, 44, encre)
        for t in textes:
            fin = manuscrit(im, (170, y), t, 46, encre)
            if barre:
                d.line((162, y + 32, min(w - 60, fin + 6), y + 24), fill=(40, 16, 60), width=4)
            y += 56
        if num == "32.":
            for k in (6, 16):
                d.line((170, y + k - 6, 820, y + k - 11), fill=(96, 14, 14), width=4)
        y += 56
    a = np.asarray(im, float)
    a = tache_sang(a, 900, 1230, 150, 5)
    a = tache_sang(a, 790, 1330, 45, 6)
    ombre = np.clip(1 - np.arange(w) / 90, 0, 1)                      # la reliure
    a *= (1 - .55 * ombre)[None, :, None]
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    empreinte(im, 760, 1130, 74, 28, force=235)
    empreinte(im, 925, 640, 56, 70, force=150)
    sortie = lumiere(poser(fond_table(1120, 1520) if 1520 <= 1120 else np.zeros((1520, 1120, 3)) + (22, 15, 10), im, (560, 760), -1.2), (.36, .26))
    f = HIST / "course_corbillards" / "images" / "registre.png"
    f.parent.mkdir(parents=True, exist_ok=True)
    if not VOULUS or f.stem in VOULUS:
        sortie.resize((1000, 1357), Image.LANCZOS).save(f)
    return f


if __name__ == "__main__":
    for fn, histoire in ((billet, "betes_arceneaux"), (registre, "course_corbillards")):
        if (HIST / histoire / "histoire.json").exists():          # sinon : histoire retirée
            print(fn())
