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


def lettre():
    """La lettre de « Gabriel » : à l'encre, et dans la marge, au crayon, la note de celui qui l'a montée."""
    w, h = 1000, 1300
    a = np.tile(np.array((222, 212, 182), float), (h, w, 1)) * (.9 + .18 * fbm(w, h, 260))[..., None]
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for y in range(250, h - 90, 82):
        d.line((70, y, w - 60, y), fill=(150, 164, 184), width=2)
    encre = (26, 42, 112)
    manuscrit(im, (600, 90), "Mobile, le dix-sept", 40, encre)
    y = 193
    for t in ("Ma Léonie,", "Je rentre. Allume la radio", "à quatre heures, je te dirai", "pourquoi je suis resté",
              "si longtemps dans l'eau.", "Laisse la lampe. Laisse", "la deuxième assiette.", "", "Je pense à tes mains.", "", "                  Gabriel."):
        if t:
            manuscrit(im, (110, y), t, 58, encre)
        y += 82
    # au crayon, dans la marge
    marge = Image.new("L", (360, 70), 0)
    ImageDraw.Draw(marge).text((6, 6), "ici, elle pleure", font=police("Inkfree.ttf", 42), fill=235)
    marge = marge.rotate(9, expand=True, resample=Image.BICUBIC)
    im.paste(Image.new("RGB", marge.size, (78, 76, 74)), (630, 505), marge)
    d.arc((590, 540, 660, 610), 100, 260, fill=(86, 84, 82), width=3)
    a = np.asarray(im, float)
    y_, x_ = np.mgrid[0:h, 0:w]
    rond = np.hypot(x_ - 790, y_ - 1010) / 130 + .25 * (fbm(w, h, 50) - .5)        # l'auréole d'une tasse mouillée
    a = melange(a, (150, 120, 76), np.exp(-((rond - 1.0) / .035) ** 2) * .55 + np.clip((1 - rond) * 3, 0, 1) * .12)
    for k in (460, 880):                                                            # les plis
        col = np.arange(h)
        a *= (1 + .10 * np.exp(-((col - k) / 4) ** 2) - .16 * np.exp(-((col - k - 7) / 6) ** 2))[:, None, None]
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    sortie = lumiere(poser(np.zeros((1420, 1120, 3)) + (30, 20, 13), im, (560, 710), 1.6), (.34, .3))
    f = HIST / "oncle_desire" / "images" / "lettre.png"
    f.parent.mkdir(parents=True, exist_ok=True)
    if not VOULUS or f.stem in VOULUS:
        sortie.resize((1000, 1268), Image.LANCZOS).save(f)
    return f


def cartes():
    """Trois cartes postales de Mobile, et le dos de l'une d'elles."""
    def vue(motif):
        w, h = 560, 370
        ciel = np.linspace(0, 1, h)[:, None, None]
        a = np.array((232, 176, 120), float) * (1 - ciel) + np.array((110, 150, 170), float) * ciel
        a = np.tile(a, (1, w, 1)) * (.9 + .2 * fbm(w, h, 90))[..., None]
        c = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(c)
        d.rectangle((0, 250, w, h), fill=(56, 92, 112))
        for i in range(26):
            d.line((30 + i * 37 % w, 262 + i * 29 % 92, 70 + i * 37 % w, 262 + i * 29 % 92), fill=(150, 184, 190), width=3)
        sombre = (38, 34, 40)
        if motif == "port":
            for x, k in ((60, 130), (250, 90), (430, 150)):
                d.line((x, 250, x, k), fill=sombre, width=7)
                d.line((x, k, x + 80, k + 40), fill=sombre, width=5)
            d.polygon([(130, 252), (330, 252), (300, 290), (160, 290)], fill=sombre)
        elif motif == "eglise":
            d.rectangle((150, 170, 410, 250), fill=sombre)
            for x in (170, 390):
                d.rectangle((x - 24, 110, x + 24, 250), fill=sombre)
                d.polygon([(x - 28, 112), (x, 40), (x + 28, 112)], fill=sombre)
        else:
            d.line((300, 330, 312, 230), fill=sombre, width=6)
            d.line((340, 330, 326, 232), fill=sombre, width=6)
            d.ellipse((270, 170, 380, 240), fill=sombre)
            d.line((282, 190, 250, 100), fill=sombre, width=14)
            d.ellipse((232, 80, 272, 108), fill=sombre)
            d.line((236, 94, 170, 104), fill=sombre, width=6)
        d.text((w // 2, 346), "SOUVENIR DE MOBILE, ALABAMA", font=police("timesbd.ttf", 26), fill=(236, 226, 196), anchor="mm")
        bord = Image.new("RGB", (w + 36, h + 36), (226, 218, 196))
        bord.paste(c, (18, 18))
        return bord

    dos = Image.new("RGB", (640, 420), (220, 208, 178))
    d = ImageDraw.Draw(dos)
    d.line((390, 30, 390, 390), fill=(120, 108, 90), width=2)
    d.rectangle((530, 28, 608, 120), outline=(120, 60, 50), width=4)
    for i in range(4):
        d.line((420, 210 + i * 46, 610, 210 + i * 46), fill=(120, 108, 90), width=2)
    encre = (26, 42, 112)
    for i, t in enumerate(("Il fait chaud.", "Je pense à tes mains", "quand tu écosses", "les haricots.", "Ne veille pas trop tard.", "       Gabriel.")):
        manuscrit(dos, (28, 40 + i * 58), t, 36, encre)
    manuscrit(dos, (424, 176), "Mme Léonie", 30, encre)
    manuscrit(dos, (424, 222), "rue Saint-Louis", 30, encre)
    fond = np.zeros((900, 1200, 3)) + (44, 30, 19)
    im = Image.fromarray((fond * (.8 + .4 * fbm(1200, 900, 140))[..., None]).astype(np.uint8))
    for feuille, pos, angle in ((vue("port"), (380, 270), 9), (vue("eglise"), (820, 300), -12), (vue("heron"), (360, 620), -5)):
        im = poser(np.asarray(im, float), feuille, pos, angle)
    ImageDraw.Draw(im).line((40, 472, 300, 452, 610, 486, 1170, 440), fill=(108, 14, 22), width=15, joint="curve")   # le ruban défait
    im = poser(np.asarray(im, float), dos, (790, 630), 4)
    sortie = lumiere(im, (.4, .34))
    f = HIST / "oncle_desire" / "images" / "cartes.png"
    f.parent.mkdir(parents=True, exist_ok=True)
    if not VOULUS or f.stem in VOULUS:
        sortie.save(f)
    return f


def fiche():
    """La fiche de l'Oncle sur Léonie, tapée à la machine, avec ses bâtons."""
    w, h = 1000, 660
    a = np.tile(np.array((216, 204, 168), float), (h, w, 1)) * (.9 + .18 * fbm(w, h, 180))[..., None]
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    d.line((0, 120, w, 120), fill=(160, 62, 54), width=4)
    for y in range(184, h - 20, 58):
        d.line((0, y, w, y), fill=(136, 150, 168), width=2)
    noir = (34, 28, 26)
    d.text((50, 70), "LÉONIE", font=police("courbd.ttf", 62), fill=noir, anchor="lm")
    d.text((950, 70), "rue Saint-Louis", font=police("cour.ttf", 32), fill=noir, anchor="rm")
    for i, t in enumerate(("Appel du 18 juin.", "Demande où est son mari.", "Sur la levée : un témoin.", "Même sang. Mains dans les poches.",
                           "Ne rien passer avant", "le vingtième mensonge.")):
        d.text((50, 160 + i * 58), t, font=police("cour.ttf", 40), fill=noir, anchor="lm")
    rouge = (132, 18, 14)
    for i in range(23):
        g, k = divmod(i, 5)
        x, y = 90 + g * 130, 560
        if k < 4:
            d.line((x + k * 22, y - 2 * (i % 3), x + k * 22 + 4, y + 62), fill=rouge, width=6)
        else:
            d.line((x - 14, y + 48, x + 84, y + 12), fill=rouge, width=6)
    manuscrit(im, (720, 565), "elle pleure bien", 38, (78, 76, 74))
    a = np.asarray(im, float)
    a = tache_sang(a, 955, 440, 30, 9)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    empreinte(im, 860, 250, 52, -24, couleur=(48, 40, 36), force=170)
    sortie = lumiere(poser(np.zeros((820, 1180, 3)) + (26, 18, 12), im, (590, 410), -2.2), (.34, .3))
    f = HIST / "oncle_desire" / "images" / "fiche.png"
    f.parent.mkdir(parents=True, exist_ok=True)
    if not VOULUS or f.stem in VOULUS:
        sortie.save(f)
    return f


if __name__ == "__main__":
    for fn in (billet, registre, lettre, cartes, fiche):
        print(fn())
