# tools/histoires/libre.py <x> <y> [z] [largeur] [profondeur] : objets solides du Vieux Carré dans un rectangle (mètres du plan).
# Pour placer un décor ou tracer un trajet ; demande out/vieux_carre (export Unreal).
import sys
from pathlib import Path
RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
from obstacles import Obstacles
if len(sys.argv) < 3:
    sys.exit("usage : libre.py <x> <y> [z] [largeur] [profondeur]")
x0, y0 = float(sys.argv[1]), float(sys.argv[2])
z = float(sys.argv[3]) if len(sys.argv) > 3 else 0.16
lx = float(sys.argv[4]) if len(sys.argv) > 4 else 12.0
ly = float(sys.argv[5]) if len(sys.argv) > 5 else 8.0
ville = RACINE / "out" / "vieux_carre"
o = Obstacles(str(ville / "unreal"), str(ville / "city.json"))
vus = {}
for i in range(int(lx / 0.5) + 1):
    for j in range(int(ly / 0.5) + 1):
        d, ob = o.plus_proche(x0 - lx / 2 + i * 0.5, y0 - ly / 2 + j * 0.5, z)
        if d < 0.4:
            c = ob.centre()
            vus[ob.ident] = (ob.nom, round(c[0], 1), round(c[1], 1))
print(f"{len(vus)} objet(s) dans {lx} x {ly} m autour de ({x0}, {y0}), z = {z}")
for n, x, y in sorted(set(vus.values())):
    print(f"  {n}  ({x}, {y})")
