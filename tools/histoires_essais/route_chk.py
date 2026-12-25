import sys, math
from pathlib import Path
R = Path("E:/Cities/CityGame"); sys.path.insert(0, str(R/"unreal/scripts"))
import obstacles
obs = obstacles.Obstacles(R/"out/vieux_carre/unreal", R/"out/vieux_carre/city.json")
def chk(pts, demi=1.2):
    for k,(a,b) in enumerate(zip(pts,pts[1:])):
        L=math.dist(a,b); n=((b[0]-a[0])/L,(b[1]-a[1])/L); t=(-n[1],n[0])
        # pour chaque décalage latéral, mètres bloqués
        res={}
        for d in (-2.4,-1.2,0,1.2,2.4):
            bl=[]
            s=0
            while s<L:
                x=a[0]+n[0]*s+t[0]*d; y=a[1]+n[1]*s+t[1]*d
                if not obs.libre(x,y,0.16,demi): bl.append(round(s))
                s+=1.0
            res[d]=(len(bl), bl[:3])
        print(k,a,b,round(L), res)
chk([(-240,104),(-157,104),(-157,-112),(166,-112),(166,-218.5),(382,-218.5),(382,-329),(-49,-329)])
