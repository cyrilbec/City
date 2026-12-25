# cherche des zones libres (rectangles) près d'un point, en mètres du plan
import sys
sys.path.insert(0, "E:/Cities/CityGame/unreal/scripts")
from obstacles import Obstacles
o = Obstacles("E:/Cities/CityGame/out/vieux_carre/unreal", "E:/Cities/CityGame/out/vieux_carre/city.json")
def libre(cx, cy, z, lx, ly, pas=0.8):
    n = 0
    y = cy - ly / 2
    while y <= cy + ly / 2:
        x = cx - lx / 2
        while x <= cx + lx / 2:
            if o.plus_proche(x, y, z)[0] < 0.4: n += 1
            x += pas
        y += pas
    return n
for nom, x0, x1, y0, y1, z in [("berge", -45, 30, -395, -370, 4.4), ("quai", -45, 45, -400, -340, 4.4), ("banc", -20, 10, -392, -376, 4.4)]:
    res = []
    x = x0
    while x <= x1:
        y = y0
        while y <= y1:
            res.append((libre(x, y, z, 13, 9), abs(x + 4.4) + abs(y + 382), x, y))
            y += 3
        x += 3
    res.sort()
    print(nom, res[:4])
print("cabanes", [(x, y, libre(x, y, 4.4, 14, 10, 0.5)) for x, y in [(14,-384),(14,-376),(-24,-384),(22,-384),(8,-386),(-30,-380)]])
for cx, cy in [(14,-384),(-24,-384)]:
    vus = {}
    for i in range(29):
        for j in range(21):
            x, y = cx - 7 + i * 0.5, cy - 5 + j * 0.5
            d, ob = o.plus_proche(x, y, 4.4)
            if d < 0.4: vus[(ob.nom, ob.ident)] = (round(ob.centre()[0] - cx, 1), round(ob.centre()[1] - cy, 1))
    print(cx, cy, list(vus.items())[:12])
