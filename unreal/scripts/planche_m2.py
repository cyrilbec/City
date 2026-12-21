"""Planches du chantier M2 (départs, arrêts, virages sur place, demi-tours) : séquences de `jeu_m2.py`, avant / après, même cadrage.

    python unreal/scripts/planche_m2.py [dossier] [étiquettes, défaut _avant,_apres] [images par ligne, défaut 8]
Écrit `planche_m2_face.png` et `planche_m2_profil.png` dans le dossier (défaut out/vieux_carre/unreal/captures/m2_departs) : une ligne par
mouvement et par étiquette, images recadrées sur le personnage ; légende : glissement des pieds de Camille (distance glissée par les pieds posés
pendant la phase, gauche + droit) lu dans `m2_mesures<ETIQ>.json`.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "m2_departs"
ETIQS = (sys.argv[2] if len(sys.argv) > 2 else "_avant,_apres").split(",")
N = int(sys.argv[3]) if len(sys.argv) > 3 else 8
MOUV = [("depart", "départ"), ("arret", "arrêt"), ("tour90", "virage sur place 90°"), ("tour180", "virage sur place 180°"), ("demitour", "demi-tour en marche")]
L, H = 640, 900                      # recadrage centré (le personnage est au milieu)
TL, TH = L // 3, H // 3
try:
    POLICE = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 13)
except OSError:
    POLICE = ImageFont.load_default()


def mesures(etiq):
    f = DOSSIER / f"m2_mesures{etiq}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def legende(m, seg):
    ph = (m.get("phases") or {}).get(seg) or {}
    c = ph.get("camille") or {}
    d = [x.get("distance_cm") for x in (c.get("gauche"), c.get("droit")) if x]
    return f"pieds posés : {round(sum(d))} cm glissés" if d else ""


for vue in ("face", "profil"):
    lignes = []
    for mv, titre in MOUV:
        for etiq in ETIQS:
            m = mesures(etiq)
            seg = f"{mv}_{vue}"
            fichiers = [f for f in DOSSIER.glob(f"m2_{seg}_*{etiq}.png") if f.stem[len(f"m2_{seg}_"):len(f.stem) - len(etiq)].isdigit()]
            fichiers.sort(key=lambda f: int(f.stem[len(f"m2_{seg}_"):len(f.stem) - len(etiq)]))
            ecart = 0.2 * max(1, round((len(fichiers) - 1) / max(N - 1, 1)))
            if len(fichiers) > N:
                pas = (len(fichiers) - 1) / (N - 1)
                fichiers = [fichiers[round(i * pas)] for i in range(N)]
            ims = []
            for f in fichiers:
                im = Image.open(f).convert("RGB")
                x0 = (im.width - L) // 2
                ims.append(im.crop((x0, 0, x0 + L, H)).resize((TL, TH)))
            bande = Image.new("RGB", (N * TL, TH + 30), (0, 0, 0))
            for i, im in enumerate(ims):
                bande.paste(im, (i * TL, 30))
            d = ImageDraw.Draw(bande)
            d.text((4, 2), f"{etiq.strip('_')} : {titre} ({vue}, environ une image toutes les {ecart:.1f} s)", fill=(255, 255, 0), font=POLICE)
            d.text((4, 16), legende(m, seg), fill=(255, 255, 255), font=POLICE)
            lignes.append(bande)
    planche = Image.new("RGB", (N * TL, sum(b.height for b in lignes)), (0, 0, 0))
    y = 0
    for b in lignes:
        planche.paste(b, (0, y))
        y += b.height
    sortie = DOSSIER / f"planche_m2_{vue}.png"
    planche.save(sortie)
    print(sortie)
