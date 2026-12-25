import json, math, sys
from PIL import Image, ImageDraw, ImageFont
d = json.load(open(r"E:/Cities/CityGame/unreal/VieuxCarre/Data/garden/garden.json", encoding="utf-8"))
def plan(nom, x0, x1, y0, y1, z, out, E=60):
    im = Image.new("RGB", (int((x1-x0)*E), int((y1-y0)*E)), "white")
    dr = ImageDraw.Draw(im); f = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 13)
    P = lambda x, y: ((x-x0)*E, (y1-y)*E)
    for q in d["boites"]:
        cx, cy, cz, hx, hy, hz = q[:6]; a = q[6] if len(q) > 6 else 0
        if not (cz-hz < z < cz+hz) or cx+hx+hy < x0 or cx-hx-hy > x1: continue
        c, s = math.cos(a), math.sin(a)
        pts = [P(cx+u*c-v*s, cy+u*s+v*c) for u, v in ((-hx,-hy),(hx,-hy),(hx,hy),(-hx,hy))]
        dr.polygon(pts, fill=(90,90,90))
    for n, L in d["copies"].items():
        for q in L:
            if x0 < q[0] < x1 and y0 < q[1] < y1 and z-1.2 < q[2] < z+.8:
                px = P(q[0], q[1]); dr.ellipse((px[0]-3, px[1]-3, px[0]+3, px[1]+3), fill=(200,40,40)); dr.text((px[0]+4, px[1]-6), n.replace("gd_m_","")[:18], font=f, fill=(150,20,20))
    for gx in range(int(math.ceil(x0)), int(x1)+1): dr.text((P(gx, y1)[0]+1, 2), str(gx), font=f, fill=(0,0,200))
    for gy in range(int(math.ceil(y0)), int(y1)+1): dr.text((2, P(x0, gy)[1]-14), str(gy), font=f, fill=(0,0,200))
    for gx in range(int(math.ceil(x0)), int(x1)+1):
        for gy in range(int(math.ceil(y0)), int(y1)+1):
            px = P(gx, gy); dr.point(px, fill=(0,0,200)); dr.ellipse((px[0]-1,px[1]-1,px[0]+1,px[1]+1), fill=(120,120,220))
    im.save(out)
if __name__ == "__main__":
    H = r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h/"
    plan("colonnes", 5, 21, 8, 24, 2.0, H + "rdc.png")
    plan("colonnes", 5, 21, 8, 24, 6.1, H + "etage.png")
    for m in d["maisons"]: print(m)
    print(sorted({k for k in d["vie"]}))
