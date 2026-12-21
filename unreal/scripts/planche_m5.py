"""Planches du chantier M5 (bordures et marches) : séquences de `jeu_m5.py`, avant / après, même cadrage (caméra fixe au droit de l'arête).

    python unreal/scripts/planche_m5.py [dossier] [étiquettes, défaut _avant,_apres] [images par ligne, défaut 7]
Écrit `planche_m5_profil.png` et `planche_m5_face.png` dans le dossier (défaut out/vieux_carre/unreal/captures/m5_marches) : pour chaque
mouvement, une ligne par étiquette ; légende lue dans `m5_mesures<ETIQ>.json` : pénétration la plus forte d'un pied dans la pierre, écart au
sol d'un pied posé (le plus grand), saut de la caméra de jeu d'une image à l'autre.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "m5_marches"
ETIQS = (sys.argv[2] if len(sys.argv) > 2 else "_avant,_apres").split(",")
N = int(sys.argv[3]) if len(sys.argv) > 3 else 7
MOUV = [("bordure_monte", "monter la bordure (13,5 cm)"), ("bordure_descend", "descendre la bordure"),
        ("marches_monte", "monter les marches du portail (4 x 12,5 cm)"), ("marches_descend", "descendre les marches")]
TL, TH = 480, 190          # bas des images seulement (de 35 % de la hauteur jusqu'en bas : jambes et marches), à peu près 1/3 de la taille
try:
    POLICE = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 14)
except OSError:
    POLICE = ImageFont.load_default()


def mesures(etiq):
    f = DOSSIER / f"m5_mesures{etiq}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def legende(m, seg):
    r = (m.get("mouvements") or {}).get(seg)
    if not r:
        return ""
    p = r.get("pied_pose_ecart_sol_cm") or {}
    cam = r.get("camera") or {}
    return (f"pénétration max {r.get('penetration_max_cm')} cm ; pied posé : écart au sol max {p.get('flottement_max')} cm, "
            f"{round(100 * (p.get('part_a_plus_de_2cm') or 0))} % des images à plus de 2 cm ; caméra : saut max {cam.get('saut_max_par_image_cm')} cm / image")


for vue in ("profil", "face"):
    lignes = []
    for mv, titre in MOUV:
        for etiq in ETIQS:
            m = mesures(etiq)
            seg = f"{mv}_{vue}"
            pre = f"m5_{seg}_"
            # les deux premières images d'une séquence peuvent précéder la mise en place de la caméra fixe : laissées de côté
            fichiers = [f for f in DOSSIER.glob(f"{pre}*{etiq}.png") if f.stem[len(pre):len(f.stem) - len(etiq)].isdigit()
                        and int(f.stem[len(pre):len(f.stem) - len(etiq)]) > 1]
            fichiers.sort(key=lambda f: int(f.stem[len(pre):len(f.stem) - len(etiq)]))
            if len(fichiers) > N:
                pas = (len(fichiers) - 1) / (N - 1)
                fichiers = [fichiers[round(i * pas)] for i in range(N)]
            bande = Image.new("RGB", (N * TL, TH + 36), (0, 0, 0))
            for i, f in enumerate(fichiers):
                im = Image.open(f).convert("RGB")
                im = im.crop((0, int(im.height * 0.35), im.width, im.height))
                bande.paste(im.resize((TL, TH)), (i * TL, 36))
            d = ImageDraw.Draw(bande)
            d.text((4, 2), f"{etiq.strip('_')} : {titre} ({vue})", fill=(255, 255, 0), font=POLICE)
            d.text((4, 19), legende(m, seg), fill=(255, 255, 255), font=POLICE)
            lignes.append(bande)
    planche = Image.new("RGB", (N * TL, sum(b.height for b in lignes)), (0, 0, 0))
    y = 0
    for b in lignes:
        planche.paste(b, (0, y))
        y += b.height
    sortie = DOSSIER / f"planche_m5_{vue}.png"
    planche.save(sortie)
    print(sortie)
