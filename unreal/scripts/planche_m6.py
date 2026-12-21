"""Planche du chantier M6 (interactions de Camille) : séquences de `jeu_m6.py` (banc de face et de profil, rambarde de face et de profil).

    python unreal/scripts/planche_m6.py [dossier] [images par ligne, défaut 8]
Écrit `planche_m6.png` dans le dossier (défaut out/vieux_carre/unreal/captures/m6_interactions) : une ligne par prise, images choisies aux
moments clés lus dans `m6_trace.json` (approche, demi-tour, s'asseoir, assise, se relever, debout ; ou approche, accoudée, redressée), légende
lue dans `m6_mesures.json`.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "m6_interactions"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 8
PRISES = [("banc_face", "banc, de face"), ("banc_profil", "banc, de profil"), ("rambarde_face", "rambarde de la berge, de trois quarts dos"),
          ("rambarde_profil", "rambarde de la berge, de profil")]
TL, TH = 400, 225
try:
    POLICE = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 14)
except OSError:
    POLICE = ImageFont.load_default()


def charge(nom):
    f = DOSSIER / nom
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


MES = charge("m6_mesures.json")


def legende(p):
    r = MES.get(p) or {}
    t = " > ".join(f"{e} {round(s, 1)} s" for e, s in r.get("etats", []))
    a = r.get("assise")
    if a:
        t += f" | bassin au-dessus de l'assise {a['bassin_au_dessus_assise_cm']} cm, écart {a['bassin_ecart_xy_cm']} cm"
    c = r.get("accoudee")
    if c:
        t += f" | penchée {c['penche_deg']} deg, coudes / lisse {c['coude_au_dessus_lisse_cm']} cm"
    return t


lignes = []
for p, titre in PRISES:
    pre = f"m6_{p}_"
    fichiers = sorted((f for f in list(DOSSIER.glob(f"{pre}*.png")) + list(DOSSIER.glob(f"{pre}*.jpg")) if f.stem[len(pre):].isdigit()), key=lambda f: int(f.stem[len(pre):]))
    if not fichiers:
        continue
    if len(fichiers) > N:
        pas = (len(fichiers) - 1) / (N - 1)
        fichiers = [fichiers[round(i * pas)] for i in range(N)]
    bande = Image.new("RGB", (N * TL, TH + 36), (0, 0, 0))
    for i, f in enumerate(fichiers):
        im = Image.open(f).convert("RGB")
        bande.paste(im.resize((TL, TH)), (i * TL, 36))
    d = ImageDraw.Draw(bande)
    d.text((4, 2), titre, fill=(255, 255, 0), font=POLICE)
    d.text((4, 19), legende(p)[:260], fill=(255, 255, 255), font=POLICE)
    lignes.append(bande)
if lignes:
    planche = Image.new("RGB", (N * TL, sum(b.height for b in lignes)), (0, 0, 0))
    y = 0
    for b in lignes:
        planche.paste(b, (0, y))
        y += b.height
    sortie = DOSSIER / "planche_m6.png"
    planche.save(sortie)
    print(sortie)
