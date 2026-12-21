"""Planche des métiers de la rue (chantier M7 : serveurs, livreurs, balayeurs) : séquences de `jeu_m7_metiers.py`.

    python unreal/scripts/planche_m7_metiers.py [dossier]
Écrit `planche_m7_metiers.png` dans le dossier (défaut out/vieux_carre/unreal/captures/m7_metiers) : une ligne par métier (travail, puis
croisement de Camille), légendes tirées de `m7m_mesures.json` et de `m7m_contacts.json` (tools/verif_metiers.py). Convertit ensuite les
captures PNG en JPEG (qualité 88) et supprime les PNG (la planche reste en PNG).
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "m7_metiers"
TL, TH, N = 400, 225, 7
try:
    POLICE = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 14)
except OSError:
    POLICE = ImageFont.load_default()
MES = json.loads((DOSSIER / "m7m_mesures.json").read_text(encoding="utf-8"))
CONTACTS = json.loads((DOSSIER / "m7m_contacts.json").read_text(encoding="utf-8")) if (DOSSIER / "m7m_contacts.json").exists() else {}


def image(nom):
    for ext in (".png", ".jpg"):
        f = DOSSIER / (Path(nom).stem + ext)
        if f.exists():
            return f
    return None


def legende(c):
    n = Path(c["image"]).stem.replace("m7m_", "")
    extra = ", ".join(f"{k} {v}" for k, v in c.items() if k in ("dist_camille", "etape", "cause", "inclinaison", "penche", "coup", "verres"))
    return f"{n} {extra}"[:60]


lignes = []
for nom in ("serveur", "livreur", "balayeur"):
    s = MES.get("sequences", {}).get(nom)
    if not s:
        continue
    caps = [c for c in s.get("captures", []) if image(c["image"])]
    travail = [c for c in caps if "_croise_" not in c["image"]]
    croise = [c for c in caps if "_croise_" in c["image"]]
    choix = (travail[:N - min(2, len(croise))] + croise[-2:])[:N]
    cr = s.get("croisement", {})
    titre = f"{nom} ({s.get('acteur')}) : Camille à {cr.get('dist_min_cm')} cm au plus près ; écarts {cr.get('ecartes')}, arrêts {cr.get('arrets')}"
    lignes.append((titre, choix))
fin = MES.get("fin", {})
t = MES.get("temps_image", {})
pied = (f"placés : {fin.get('serveurs')} serveurs, {fin.get('livreurs')} livreurs, {fin.get('balayeurs')} balayeurs ; contacts avec les objets : "
        f"{CONTACTS.get('contacts', '?')} sur {CONTACTS.get('positions', '?')} positions relevées ; greffon {fin.get('ms_moyen')} ms par image (max {fin.get('ms_max')}) ; "
        + " ; ".join(f"{k} {(v.get('csv') or {}).get('FrameTime', {}).get('mediane')} ms" for k, v in t.items()))
H = 24 + len(lignes) * (TH + 44) + 30
W = N * TL
pl = Image.new("RGB", (W, H), (24, 24, 26))
d = ImageDraw.Draw(pl)
y = 10
for titre, caps in lignes:
    d.text((8, y), titre, fill=(235, 235, 235), font=POLICE)
    y += 20
    for i, c in enumerate(caps):
        im = Image.open(image(c["image"])).convert("RGB").resize((TL, TH))
        pl.paste(im, (i * TL, y))
        d.text((i * TL + 4, y + TH + 2), legende(c), fill=(200, 200, 200), font=POLICE)
    y += TH + 24
d.text((8, y + 4), pied[:260], fill=(235, 235, 190), font=POLICE)
pl.save(DOSSIER / "planche_m7_metiers.png")
for f in DOSSIER.glob("m7m_*.png"):
    Image.open(f).convert("RGB").save(f.with_suffix(".jpg"), quality=88)
    f.unlink()
print("planche :", DOSSIER / "planche_m7_metiers.png")
