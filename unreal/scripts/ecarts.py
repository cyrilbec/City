"""Écarts de ton entre Cycles (out/<ville>/rendu_<vue>.png) et Unreal (captures/ue_<vue>.png) : luminance moyenne, percentiles 5/50/95, saturation moyenne, ombre (moyenne du quart le plus sombre).
    python unreal/scripts/ecarts.py [dossier des captures] [vues] [étiquette]
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

VILLE = Path(__file__).resolve().parents[2] / "out" / "vieux_carre"
caps = Path(sys.argv[1]) if len(sys.argv) > 1 else VILLE / "unreal" / "captures"
vues = (sys.argv[2] if len(sys.argv) > 2 else "rue,angle,square,aerien,nuit").split(",")
etiq = ("_" + sys.argv[3]) if len(sys.argv) > 3 else ""


def stats(f):
    a = np.asarray(Image.open(f).convert("RGB").resize((480, 270)), dtype=np.float32) / 255
    y = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    mx, mn = a.max(-1), a.min(-1)
    sat = float(np.mean((mx - mn) / np.maximum(mx, 1e-4)))
    p = np.percentile(y, [5, 50, 95])
    ombre = y[y <= np.percentile(y, 25)]
    # balance bleu/rouge dans l'ombre : > 1 = ombre bleue
    m = y <= np.percentile(y, 25)
    br = float(a[..., 2][m].mean() / max(a[..., 0][m].mean(), 1e-4))
    return dict(moy=y.mean(), p5=p[0], p50=p[1], p95=p[2], sat=sat, ombre=ombre.mean(), br=br)


for v in vues:
    g, d = VILLE / f"rendu_{v}.png", caps / f"ue_{v}{etiq}.png"
    if not (g.exists() and d.exists()):
        continue
    a, b = stats(g), stats(d)
    print(f"{v:7s}", "  ".join(f"{k} {a[k]:.3f}/{b[k]:.3f}" for k in a))
