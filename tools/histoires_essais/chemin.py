# chemin carrossable (A* 0,5 m, à 1,25 m au moins des obstacles) le long d'une polyligne de rues
import sys, math, heapq
from pathlib import Path
R = Path("E:/Cities/CityGame"); sys.path.insert(0, str(R/"unreal/scripts"))
import obstacles
obs = obstacles.Obstacles(R/"out/vieux_carre/unreal", R/"out/vieux_carre/city.json")
PAS = 0.5
_c = {}
def cout(i, j):
    k = (i, j)
    if k not in _c:
        x, y = i*PAS, j*PAS
        _c[k] = None if not obs.libre(x, y, 0.16, 1.2) else (1.0 if obs.libre(x, y, 0.16, 2.2) else 4.0)
    return _c[k]
def dist_seg(p, a, b):
    ax, ay = a; bx, by = b; dx, dy = bx-ax, by-ay
    t = max(0, min(1, ((p[0]-ax)*dx+(p[1]-ay)*dy)/(dx*dx+dy*dy)))
    return math.hypot(p[0]-ax-t*dx, p[1]-ay-t*dy)
def proche(p, ou):
    i0, j0 = round(p[0]/PAS), round(p[1]/PAS)
    for r in range(0, 20):
        c = [(i0+a, j0+b) for a in range(-r, r+1) for b in range(-r, r+1) if max(abs(a), abs(b)) == r and cout(i0+a, j0+b) is not None and ou((i0+a)*PAS, (j0+b)*PAS)]
        if c: return min(c, key=lambda q: math.hypot(q[0]-i0, q[1]-j0))
    raise SystemExit("aucune case libre près de %s" % (p,))
def astar(s, g, a, b, larg=5.5):
    dans = lambda i, j: dist_seg((i*PAS, j*PAS), a, b) <= larg
    ouvert = [(0, 0, s)]; prix = {s: 0}; de = {s: None}
    while ouvert:
        _, c, q = heapq.heappop(ouvert)
        if q == g: break
        if c > prix[q]: continue
        for di, dj in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
            n = (q[0]+di, q[1]+dj)
            w = cout(*n)
            if w is None or not dans(*n): continue
            nc = c + w*math.hypot(di, dj)
            if nc < prix.get(n, 1e18):
                prix[n] = nc; de[n] = q
                heapq.heappush(ouvert, (nc+math.dist(n, g), nc, n))
    if g not in de:
        best = min(de, key=lambda n: math.dist(n, g))
        raise SystemExit("bloqué entre %s et %s ; atteint (%.1f, %.1f)" % (a, b, best[0]*PAS, best[1]*PAS))
    p = []
    while g is not None: p.append(g); g = de[g]
    return [(i*PAS, j*PAS) for i, j in p[::-1]]
def libre_ligne(a, b):
    n = int(math.dist(a, b)/0.4)+1
    return all(cout(round((a[0]+(b[0]-a[0])*k/n)/PAS), round((a[1]+(b[1]-a[1])*k/n)/PAS)) is not None for k in range(n+1))
def simplifie(p, maxi=25.0):
    out = [p[0]]; i = 0
    while i < len(p)-1:
        j = i+1
        for k in range(i+2, len(p)):
            if math.dist(p[i], p[k]) > maxi: break
            if libre_ligne(p[i], p[k]): j = k
        out.append(p[j]); i = j
    return [(round(x, 2), round(y, 2)) for x, y in out]
def chemin(pts):
    tout = []
    prev = proche(pts[0], lambda x, y: True)
    for k, (a, b) in enumerate(zip(pts, pts[1:])):
        fin = proche(b, lambda x, y: True)
        seg = astar(prev, fin, a, b)
        tout += seg if not tout else seg[1:]
        prev = fin
    return simplifie(tout)
