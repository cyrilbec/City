"""Planche du lot 1 (grillage des portes-fenêtres, porte qui se referme seule, vues lointaines après HLOD) : captures de `jeu_lot1.py`.

    python unreal/scripts/planche_lot1.py [dossier]
Convertit d'abord les captures PNG du dossier en JPEG (qualité 88, les PNG sont effacés), puis écrit `planche_lot1.png` (trois lignes,
légendes lues dans `lot1_mesures.json`).
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "lot1"
TL, TH = 480, 270
try:
    POLICE = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 15)
except OSError:
    POLICE = ImageFont.load_default()

for f in DOSSIER.glob("l1_*.png"):
    Image.open(f).convert("RGB").save(f.with_suffix(".jpg"), quality=88)
    f.unlink()
MES = json.loads((DOSSIER / "lot1_mesures.json").read_text(encoding="utf-8")) if (DOSSIER / "lot1_mesures.json").exists() else {}


def ligne(titre, noms):
    fichiers = [f for f in (DOSSIER / f"l1_{n}.jpg" for n in noms) if f.exists()]
    if not fichiers:
        return None
    bande = Image.new("RGB", (4 * TL, TH + 40), (0, 0, 0))
    for i, f in enumerate(fichiers[:4]):
        bande.paste(Image.open(f).convert("RGB").resize((TL, TH)), (i * TL, 40))
    d = ImageDraw.Draw(bande)
    d.text((4, 2), titre[:220], fill=(255, 255, 0), font=POLICE)
    if len(titre) > 220:
        d.text((4, 20), titre[220:440], fill=(255, 255, 0), font=POLICE)
    return bande


emb, ref = MES.get("dans_embrasure", {}), MES.get("refermee_seule", {})
lignes = [
    ligne(f"grillage losange solidaire du vantail : fermée (rue, de près), ouverte par le joueur (rue, salle) ; ouverte : p {MES.get('ouverte', {}).get('p')}, "
          f"lacets {MES.get('ouverte', {}).get('lacets')}", ["1_grillage_fermee", "2_grillage_fermee_pres", "3_ouverte_rue", "4_ouverte_salle"]),
    ligne(f"se referme seule : délai tiré {MES.get('delai_tire_s')} s ; le joueur dans l'embrasure {emb.get('duree_s')} s après l'ouverture : vise {emb.get('vise')}, "
          f"p {emb.get('p')} (gênée : {emb.get('gene_toujours')}) ; elle s'éloigne : fermeture {ref.get('apres_depart_s')} s après, en {ref.get('duree_fermeture_s')} s, "
          f"lacets {ref.get('lacets')} ; autres baies inchangées : {MES.get('autres_baies_ok')}",
          ["5_embrasure_ouverte_36s", "6_se_referme", "7_refermee_seule"]),
    ligne("vues lointaines après HLOD (pion à plus de 1 km : cathédrale et berge hors chargement) : " +
          ", ".join(f"{k[2:]} caméra à {v.get('camera_a_m')} m" for k, v in (MES.get("loin") or {}).items()),
          ["8_loin_fleuve", "9_loin_haut", "10_loin_rue"]),
]
lignes = [x for x in lignes if x]
if lignes:
    p = Image.new("RGB", (lignes[0].width, sum(x.height for x in lignes)))
    y = 0
    for x in lignes:
        p.paste(x, (0, y))
        y += x.height
    p.save(DOSSIER / "planche_lot1.png")
    print("planche :", DOSSIER / "planche_lot1.png", p.size)
