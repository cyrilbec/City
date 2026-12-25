import struct, math, sys, numpy as np
from PIL import Image, ImageDraw
b=open('E:/Cities/CityGame/unreal/VieuxCarre/Data/bayou/grille.bin','rb').read()
NX,NY,P=struct.unpack('<iii',b[:12]); Pas=P/100
H=np.frombuffer(b,'<i2',NX*NY,12).reshape(NY,NX)/100.0
O=np.frombuffer(b,'u1',NX*NY,12+NX*NY*2).reshape(NY,NX)
def sol(x,y):
    u=min(max(x/Pas,0),NX-1.001); v=min(max(y/Pas,0),NY-1.001); i,j=int(u),int(v); a,c=u-i,v-j
    return (H[j,i]*(1-a)+H[j,i+1]*a)*(1-c)+(H[j+1,i]*(1-a)+H[j+1,i+1]*a)*c
PTS=[(2.3,0),(1.5,.55),(1.5,-.55),(0,.7),(0,-.7),(-1.3,.65),(-1.3,-.65),(-2.2,.3),(-2.2,-.3)]
def libre(x,y,l):
    c,s=math.cos(l),math.sin(l)
    for px,py in PTS:
        u=x+px*c-py*s; v=y+px*s+py*c
        if u<4 or v<4 or u>(NX-1)*Pas-4 or v>(NY-1)*Pas-4 or sol(u,v)>-0.28 or O[int(round(v/Pas)),int(round(u/Pas))]: return False
    return True
def carte(x0,y0,x1,y1,nom,pts=()):
    k=12
    im=Image.new('RGB',(int((x1-x0)*k),int((y1-y0)*k)),(120,100,60)); d=ImageDraw.Draw(im)
    for iy in range(im.size[1]//3):
        for ix in range(im.size[0]//3):
            x=x0+ix*3/k; y=y1-iy*3/k
            s=sol(x,y); o=O[int(round(y/Pas)),int(round(x/Pas))]
            col=(200,60,60) if o else (40,70,140) if s<-0.28 else (90,120,90) if s<0.1 else (150,130,90)
            d.rectangle([ix*3,iy*3,ix*3+2,iy*3+2],fill=col)
    for n,(x,y) in enumerate(pts):
        u,v=(x-x0)*k,(y1-y)*k; d.ellipse([u-4,v-4,u+4,v+4],fill=(255,255,0)); d.text((u+6,v-6),str(n),fill=(255,255,255))
    im.save(nom)
