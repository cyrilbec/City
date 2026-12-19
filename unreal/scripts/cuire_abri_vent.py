"""Cuit la carte d'abri du vent : où les bâtiments coupent le vent (rues étroites) et où il souffle librement (places, fleuve, grands carrefours).
Hors Unreal et hors Blender (numpy + Pillow) : emprises des bâtiments de `out/<ville>/city.json` tracées au sol (poids = hauteur / 12 m, plafonné à 1), floutées (gaussienne de 10 m :
l'abri d'un bâtiment s'étend sur quelques fois sa hauteur), ouverture = 1 - 1,7 x couverture, bornée à 0,2 ; 1 = vent libre.
    python unreal/scripts/cuire_abri_vent.py [dossier de sortie]      (défaut : out/vieux_carre/unreal/textures/abri : abri_vent.png, 1024 x 512, niveaux de gris, 8 bits)
Emprise : x de -800 à 800 m (repère de Blender), y de -400 à 400 m, 1,5625 m par pixel ; ligne 0 = y = +400 (nord). Lue par tissus.py et vent_vegetal.py (UV = ((x + 800) / 1600, (400 + Y) / 800),
Y = ordonnée du monde d'Unreal en mètres = -y de Blender), importée sous /Game/Ville/Textures/T_AbriVent par materiaux_ue.textures_de_ville.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

RACINE = Path(__file__).resolve().parents[2]
VILLE = RACINE / "out" / "vieux_carre"
sortie = Path(sys.argv[1]) if len(sys.argv) > 1 else VILLE / "unreal" / "textures" / "abri"
sortie.mkdir(parents=True, exist_ok=True)
W, H = 1024, 512
X0, X1, Y0, Y1 = -800.0, 800.0, -400.0, 400.0
SIGMA_M = 10.0

ville = json.loads((VILLE / "city.json").read_text(encoding="utf-8"))
px = lambda x, y: ((x - X0) / (X1 - X0) * W, (Y1 - y) / (Y1 - Y0) * H)
# couverture : on trace du plus bas au plus haut, le plus haut garde sa valeur
volumes = sorted(((v["height"], v["poly"]["pts"]) for b in ville["buildings"] for v in b["volumes"]), key=lambda t: t[0])
couv = Image.new("L", (W, H), 0)
d = ImageDraw.Draw(couv)
for h, pts in volumes:
    d.polygon([px(*p) for p in pts], fill=int(255 * min(h / 12.0, 1.0)))
m_par_px = (X1 - X0) / W
f = couv.filter(ImageFilter.GaussianBlur(SIGMA_M / m_par_px))
c = np.asarray(f, dtype=np.float64) / 255.0
ouv = np.clip(1.0 - 1.7 * c, 0.2, 1.0)
Image.fromarray((ouv * 255.0 + 0.5).astype(np.uint8), "L").save(sortie / "abri_vent.png")
print("abri_vent.png :", W, "x", H, "ouverture min", round(float(ouv.min()), 2), "moyenne", round(float(ouv.mean()), 2))
