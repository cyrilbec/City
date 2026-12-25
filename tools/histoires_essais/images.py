# Images examinées dans le pilote (dessinées, aucun fichier extérieur hormis les polices de Windows).
import random, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter
D = r"E:/Cities/CityGame/unreal/VieuxCarre/Data/histoires/chien_qui_attend/images/"
F = "C:/Windows/Fonts/"
def fonte(n, t): return ImageFont.truetype(F + n, t)
def fond(w, h, c, grain, seed):
    r = random.Random(seed)
    im = Image.new("RGB", (w, h), c)
    px = im.load()
    for y in range(h):
        for x in range(w):
            g = r.randint(-grain, grain)
            px[x, y] = tuple(max(0, min(255, v + g)) for v in px[x, y])
    return im
def centre(d, y, t, f, c, w): d.text(((w - d.textlength(t, font=f)) / 2, y), t, font=f, fill=c)

# médaille
w = h = 720
im = fond(w, h, (38, 30, 24), 6, 1)
d = ImageDraw.Draw(im)
d.ellipse((60, 90, 660, 690), fill=(96, 72, 26))
for i in range(60):
    k = i / 60
    d.ellipse((70 + i * 2.6, 100 + i * 2.2, 650 - i * 2.6, 680 - i * 3.0), outline=(int(150 + 60 * k), int(112 + 56 * k), int(42 + 32 * k)), width=4)

d.ellipse((328, 30, 392, 124), outline=(170, 134, 60), width=14)
centre(d, 268, "PISTACHE", fonte("georgiab.ttf", 74), (60, 42, 14), w)
for i, t in enumerate(["Si je suis seule,", "c'est qu'il", "ne va pas bien."]):
    centre(d, 376 + i * 52, t, fonte("georgiai.ttf", 40), (66, 46, 16), w)
centre(d, 556, "A. Rousselle", fonte("Inkfree.ttf", 46), (72, 52, 20), w)
im.filter(ImageFilter.GaussianBlur(0.6)).save(D + "medaille.png")

# reçu du prêteur
w, h = 640, 760
im = fond(w, h, (222, 207, 172), 9, 2)
d = ImageDraw.Draw(im)
d.rectangle((24, 24, w - 24, h - 24), outline=(96, 66, 40), width=3)
d.rectangle((34, 34, w - 34, h - 34), outline=(96, 66, 40), width=1)
centre(d, 58, "TROSCLAIR", fonte("georgiab.ttf", 62), (48, 32, 20), w)
centre(d, 134, "PRÊTS SUR GAGES — RUE ROYALE", fonte("georgia.ttf", 24), (72, 50, 32), w)
d.line((70, 180, w - 70, 180), fill=(96, 66, 40), width=2)
lignes = [("Reçu n°", "47"), ("Objet", "trompette si bémol"), ("État", "bosse au pavillon"), ("Avance", "45 $"), ("Rachat", "60 $ sous 30 jours"), ("Déposant", "— (un coursier)")]
for i, (a, b) in enumerate(lignes):
    y = 214 + i * 66
    d.text((66, y), a, font=fonte("georgia.ttf", 27), fill=(72, 50, 32))
    d.text((270, y - 6), b, font=fonte("Inkfree.ttf", 36), fill=(30, 42, 90))
    d.line((262, y + 36, w - 66, y + 36), fill=(150, 126, 96), width=1)
centre(d, 646, "La maison ne pose pas de questions.", fonte("georgiai.ttf", 26), (90, 62, 40), w)
d.ellipse((500, 530, 614, 636), outline=(150, 40, 34), width=5)
d.text((514, 564), "PAYÉ", font=fonte("georgiab.ttf", 32), fill=(150, 40, 34))
im.rotate(-2.2, resample=Image.BICUBIC, fillcolor=(30, 24, 20), expand=True).save(D + "gage.png")
print("ok")

# la cassette
D2 = r"E:/Cities/CityGame/unreal/VieuxCarre/Data/histoires/voix_sur_la_bande/images/"
w, h = 760, 520
im = fond(w, h, (34, 26, 22), 5, 3)
d = ImageDraw.Draw(im)
d.rounded_rectangle((40, 60, 720, 480), 26, fill=(28, 28, 30), outline=(86, 86, 90), width=3)
d.rounded_rectangle((80, 90, 680, 360), 10, fill=(216, 202, 166))
d.rectangle((80, 150, 680, 160), fill=(140, 52, 40))
d.text((104, 100), "A", font=fonte("georgiab.ttf", 42), fill=(70, 40, 30))
centre(d, 100, "Pour Odette", fonte("Inkfree.ttf", 46), (30, 42, 90), w)
d.rounded_rectangle((200, 200, 560, 310), 55, fill=(20, 18, 18))
for x in (268, 492):
    d.ellipse((x - 38, 217, x + 38, 293), fill=(212, 212, 208))
    for k in range(6):
        a = k * math.pi / 3
        d.line((x + 12 * math.cos(a), 255 + 12 * math.sin(a), x + 26 * math.cos(a), 255 + 26 * math.sin(a)), fill=(40, 40, 40), width=6)
d.rectangle((318, 236, 442, 274), fill=(70, 46, 34))
d.text((104, 316), "face B :  Clovis. Tu sais.", font=fonte("Inkfree.ttf", 34), fill=(120, 26, 20))
d.polygon([(170, 480), (210, 392), (550, 392), (590, 480)], fill=(44, 44, 48))
for x in (240, 320, 440, 520): d.ellipse((x - 11, 424, x + 11, 446), fill=(12, 12, 12))
im.save(D2 + "cassette.png")
print("ok2")
