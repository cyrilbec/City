import sys, json, math
from carte_locale import obs
def fautes(pts, r=0.32):
    out=[]
    for (ax,ay),(bx,by) in zip(pts,pts[1:]):
        L=math.hypot(bx-ax,by-ay); n=int(L/0.25)+1
        for k in range(n+1):
            x=ax+(bx-ax)*k/n; y=ay+(by-ay)*k/n
            if not obs.libre(x,y,0.16,r):
                o=obs.plus_proche(x,y,0.16)
                out.append((round(x,1),round(y,1),str(o[1].nom if isinstance(o,tuple) else o)[:40] if o else None)); break
    return out
routes={
 "pistache":[(-8,-226),(-11,-220.5),(-20,-219),(-34,-218.5),(-43,-215),(-46.8,-208),(-47,-170),(-47,-130),(-46.5,-116),(-43,-111),(-40,-109),(-36.2,-107.9)],
 "gaston":[(-33,-108),(-24,-111),(0,-111.5),(30,-111.5),(52,-112),(57.3,-121),(57.3,-160),(57.3,-200),(57,-214),(53,-219.5),(46,-223)],
 "anatole":[(62,-219),(75,-218.5),(88,-215.8),(97,-216),(99,-213.3)],
 "joueur":[(99,-215.5),(88,-216),(60,-219.5),(58,-240),(58,-320),(52,-330),(12,-337.5),(8,-340),(4,-345),(4,-372),(-4,-378),(-4.4,-380.5)],
}
for n,p in routes.items():
    L=sum(math.dist(a,b) for a,b in zip(p,p[1:]))
    print(n, round(L), fautes(p))
