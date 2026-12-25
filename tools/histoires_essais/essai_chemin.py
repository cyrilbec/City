import sys, math; sys.path.insert(0, ".")
from chemin import *
a = chemin([(-235,104),(-157,104),(-157,-112),(166,-112),(382,-112),(382,-295)])
print(len(a), a)
print(round(sum(math.dist(p,q) for p,q in zip(a,a[1:]))))
b = chemin([(382,-295),(382,-329),(-49,-329)])
print(len(b), b)
