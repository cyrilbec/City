"""Liste lisible et carte des points d'intérêt (data/carte/points_interet.json).

    python tools/carte_poi.py      écrit docs/POINTS_INTERET.md et out/carte/points_interet.jpg
"""
import collections
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

R = Path(__file__).resolve().parent.parent
NOMS = {0: "Campagne de liaison", 1: "Hautes montagnes", 2: "Fjords", 3: "Forêt des géants", 4: "Monts de la Brume",
        5: "Gorges", 6: "Terres rouges", 7: "Grand lac", 8: "Pinèdes et tourbières", 9: "Prairies fleuries",
        10: "Bayou", 11: "Delta", 12: "Route du fleuve", 13: "Garden District", 14: "Vieux Carré", 15: "Plages et îles",
        16: "Zone industrielle", 17: "Faubourgs"}
STYLE = {"haut_lieu": ("#ffd23f", 13), "lieu": ("#ffffff", 9), "decouverte": ("#ff5a36", 5)}


def liste(points):
    c = collections.Counter(p["niveau"] for p in points)
    t = ["# Points d'intérêt de la grande carte", "",
         "Fait par `python tools/carte_poi.py` à partir de `data/carte/points_interet.json` (c'est ce fichier qu'on modifie).",
         "Lieux et noms inventés, sauf ceux déjà construits. Années 1920. Sans histoire ni mission.", "",
         f"**{c['haut_lieu']} hauts lieux, {c['lieu']} lieux, {c['decouverte']} découvertes.**", ""]
    for z in sorted(NOMS, key=lambda z: (z == 0, z)):
        ici = [p for p in points if (p.get("zone") or 0) == z]
        if not ici:
            continue
        t += [f"## {z}. {NOMS[z]}" if z else f"## {NOMS[z]}", ""]
        for niveau, titre in (("haut_lieu", "Haut lieu"), ("lieu", "Lieux")):
            sel = [p for p in ici if p["niveau"] == niveau]
            if sel:
                t += [f"**{titre}**", ""] + [f"- **{p['nom']}** : {p['contenu']} *{p['vie']}*" for p in sel] + [""]
        sel = [p for p in ici if p["niveau"] == "decouverte"]
        if sel:
            t += [f"**Découvertes ({len(sel)})** : " + " ; ".join(p["nom"] for p in sel) + ".", ""]
    (R / "docs" / "POINTS_INTERET.md").write_text("\n".join(t), encoding="utf-8", newline="\n")


def carte(points):
    m = json.loads((R / "out/carte/monde.json").read_text(encoding="utf-8"))
    g = np.load(R / "out/carte/monde.npz")
    x0, y0, pas = -8300.0, -6900.0, float(m["pas"])          # repère de tools/carte_monde.py
    h, eau = g["h"], g["eau"] > 0
    gy, gx = np.gradient(h, pas)
    ombre = np.clip(0.82 + (gx - gy) * 0.35, 0.45, 1.2)[..., None]
    img = g["sol"].astype(np.float32) * ombre
    img[eau] = g["ceau"][eau]
    img[(h < 0) & ~eau] = (24, 52, 82)                      # la mer
    im = Image.fromarray(np.clip(img[::-1], 0, 255).astype(np.uint8))          # nord en haut
    ny = im.height
    d = ImageDraw.Draw(im)
    px = lambda p: ((p[0] - x0) / pas, ny - 1 - (p[1] - y0) / pas)
    for cle, coul in (("routes", "#5b3a1e"), ("sentiers", "#f2e6c8"), ("chemins", "#e2c98a")):
        for l in m.get(cle, []):
            pts = l["pts"] if isinstance(l, dict) else l
            d.line([px(p) for p in pts], fill=coul, width=2)
    for niveau in ("decouverte", "lieu", "haut_lieu"):
        coul, r = STYLE[niveau]
        for p in points:
            if p["niveau"] == niveau:
                x, y = px(p["xy"])
                d.ellipse([x - r, y - r, x + r, y + r], fill=coul, outline="#101010", width=2)
    police = ImageFont.truetype("C:/Windows/Fonts/georgiab.ttf", 34)
    d.rectangle([20, 20, 620, 190], fill="#efe6cc")
    c = collections.Counter(p["niveau"] for p in points)
    for i, (niveau, nom) in enumerate((("haut_lieu", "hauts lieux"), ("lieu", "lieux"), ("decouverte", "découvertes"))):
        coul, r = STYLE[niveau]
        y = 55 + 48 * i
        d.ellipse([60 - r, y - r, 60 + r, y + r], fill=coul, outline="#101010", width=2)
        d.text((100, y - 20), f"{c[niveau]} {nom}", font=police, fill="#1c1c1c")
    im.save(R / "out/carte/points_interet.jpg", quality=90)


if __name__ == "__main__":
    P = json.loads((R / "data/carte/points_interet.json").read_text(encoding="utf-8"))
    liste(P)
    carte(P)
    print(len(P), "points : docs/POINTS_INTERET.md, out/carte/points_interet.jpg")
