"""Relief du village du bayou, échantillonné depuis la maquette (tools/bayou_blender.py), pour tools/bayou_plan.py.

    blender -b --factory-startup --python-exit-code 1 -P tools/bayou_relief.py [-- --out <dossier>]

Écrit dans out/bayou/plan/ (ou --out) : mock_h.npy (hauteur(x, y) : x de -80 à 170, y de -60 à 70, pas de 0,5 m) et
mock_b.npy (berge(x) : x de -700 à 800 exclu, pas de 0,5 m). bayou_plan.py le lance de lui-même s'ils manquent ou datent.
"""
import sys
from pathlib import Path

import numpy as np

_ICI = Path(__file__).resolve().parent
_arg = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
# noms avec « _ » : la maquette, exécutée dans ce même module, définit ses propres RACINE et SORTIE
_DOSSIER = Path(_arg[_arg.index("--out") + 1]) if "--out" in _arg else _ICI.parent / "out" / "bayou" / "plan"

sys.path.insert(0, str(_ICI))
_src = open(_ICI / "bayou_blender.py", encoding="utf-8").read().replace("\r", "").rsplit("if __name__", 1)[0]
exec(compile(_src, "bayou_blender", "exec"), sys.modules["__main__"].__dict__)          # comme bayou_export.py : le module se croit __main__
import bayou_maison                                                                     # noqa: E402,F401  hauteur() lit ses terre-pleins

_X, _Y = np.arange(-80, 170.01, .5), np.arange(-60, 70.01, .5)
_DOSSIER.mkdir(parents=True, exist_ok=True)
np.save(_DOSSIER / "mock_h.npy", np.array([[hauteur(float(x), float(y)) for x in _X] for y in _Y], np.float32))
np.save(_DOSSIER / "mock_b.npy", np.array([berge(float(x)) for x in np.arange(-700, 800, .5)], np.float32))
print("[bayou] relief du village :", _DOSSIER, flush=True)
