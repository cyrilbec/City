from PIL import Image, ImageDraw, ImageFont
import glob, os
f = sorted(glob.glob("casting/*.png")); c = 9; w, h = 200, 300
P = Image.new("RGB", (w*c, h*-(-len(f)//c)), (70, 74, 80)); F = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 14)
for i, q in enumerate(f):
    im = Image.open(q).convert("RGBA").resize((w, h), 1)
    bg = Image.new("RGBA", (w, h), (70, 74, 80, 255)); bg.alpha_composite(im); d = ImageDraw.Draw(bg)
    d.text((3, 3), os.path.basename(q)[:-4], font=F, fill=(255, 230, 120)); P.paste(bg.convert("RGB"), (i % c * w, i // c * h))
P.save("lineup.jpg", quality=88)
