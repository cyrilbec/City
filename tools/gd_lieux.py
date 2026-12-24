"""Lieux du Garden District (chantier M40) : écrit les maillages gd_* (cimetière, café, maisons, hôtel), leurs matières et leur pose.

    blender -b --factory-startup -P tools/gd_lieux.py [-- cimetiere,cafe,maisons,hotel]

Pose : gd_lieux_pose.py, d'après les emprises de out/bayou/ue/gd_plan.json."""
import importlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gd_lieux_base as base  # noqa: E402
import gd_lieux_pose as pose  # noqa: E402

QUOI = sys.argv[sys.argv.index("--") + 1].split(",") if "--" in sys.argv else ["cimetiere", "cafe", "maisons", "hotel"]
for q in QUOI:
    importlib.import_module("gd_lieux_" + q).construit()

# lots et matières gardés d'une exécution partielle à l'autre
F = base.SORTIE / "gd_lieux_lots.json"
L = json.loads(F.read_text(encoding="utf-8")) if F.exists() else dict(lots={}, modules={})
L["lots"].update(base.LOTS), L["modules"].update(base.FAITS)
F.write_text(json.dumps(L), encoding="utf-8")
for k in ("gd_blanc", "gd_creme", "gd_clin_ivoire", "gd_clin_rose", "gd_boiserie", "gd_brique", "gd_beton", "gd_pave_brique", "gd_ardoise", "gd_ardoise_brune"):
    base.MATIERES.get(k, {}).setdefault("crasse", .55)          # la même patine que gd_export.py
f = base.SORTIE / "matieres_garden.json"                        # à nom égal, la matière de gd_export.py prime
deja = json.loads(f.read_text(encoding="utf-8"))["matieres"] if f.exists() else {}
json.dump(dict(matieres={k: v for k, v in base.MATIERES.items() if k not in deja}, modules=L["modules"]), open(base.SORTIE / "matieres_garden2.json", "w"), indent=0)
pose.ecrit(base.SORTIE, L["lots"])
print("[gd2] fini", sum(base.FAITS.values()), "faces", flush=True)
