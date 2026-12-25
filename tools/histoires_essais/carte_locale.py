# vue de dessus des objets solides autour d'un point (metres du plan) -> PNG
import sys, json
from pathlib import Path
R = Path("E:/Cities/CityGame")
sys.path.insert(0, str(R/"unreal/scripts"))
import obstacles
from PIL import Image, ImageDraw
obs = obstacles.Obstacles(R/"out/vieux_carre/unreal", R/"out/vieux_carre/city.json")
def carte(x0,y0,x1,y1,nom,echelle=10, pts=()):
    W,H=int((x1-x0)*echelle),int((y1-y0)*echelle)
    im=Image.new("RGB",(W,H),(255,255,255)); d=ImageDraw.Draw(im)
    step=0.25
    y=y0
    while y<y1:
        x=x0
        while x<x1:
            if not obs.libre(x,y,0.16,0.35):
                px,py=(x-x0)*echelle,(y1-y)*echelle
                d.rectangle([px,py-step*echelle,px+step*echelle,py],fill=(90,90,90))
            x+=step
        y+=step
    for gx in range(int(x0//10*10), int(x1)+10, 10):
        d.text(((gx-x0)*echelle+2,2),str(gx),fill=(200,0,0)); d.line([((gx-x0)*echelle,0),((gx-x0)*echelle,6)],fill=(200,0,0))
    for gy in range(int(y0//10*10), int(y1)+10, 10):
        d.text((2,(y1-gy)*echelle-5),str(gy),fill=(200,0,0))
    for i,(px,py) in enumerate(pts):
        u,v=(px-x0)*echelle,(y1-py)*echelle
        d.ellipse([u-4,v-4,u+4,v+4],fill=(220,0,0)); d.text((u+5,v-5),str(i),fill=(0,0,220))
    im.save(nom)
