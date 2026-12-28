"""Planche du chantier M3 (regard du joueur et des passants) : séquences de `jeu_regard.py`.

    python unreal/scripts/planche_m3.py [dossier] [images par ligne, défaut 7]
Écrit `planche_m3.png` dans le dossier (défaut out/vieux_carre/unreal/captures/m3_regard) : une ligne par séquence (passant croisé,
passant qui la regarde, musicien, vitrine, gros plan, pigeon qui s'envole, conversation D4). Pour chaque séquence, les images retenues
vont de juste avant le premier choix de cible au retour de la tête dans l'axe ; légende sous chaque image : cible, lacet de la tête et des
yeux du joueur (degrés, + vers sa droite), poids du coup d'œil du passant, lus dans `m3_mesures.json`.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "m3_regard"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 7
TL, TH = 400, 225
LIGNES = [("passant", "le joueur et un passant qui la croise"),
          ("regardeur", "un passant de la part qui regarde : il tourne la tête vers elle en la croisant"),
          ("musicien", "un musicien à 60° sur sa gauche"),
          ("vitrine_0", "une vitrine à 50° sur sa droite"),
          ("vitrine_1", "gros plan : les yeux partent d'abord, la tête suit, puis retour dans l'axe"),
          ("pigeon", "un pigeon s'envole devant elle"),
          ("d4", "conversation D4 (le regard M3 se coupe ; la conversation n'est pas modifiée)")]
try:
    POLICE = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 14)
except OSError:
    POLICE = ImageFont.load_default()


def choisir(caps):
    """Indices retenus : deux images avant le premier regard dont on voit le départ, sa durée, le retour (tête à moins de 3°)."""
    if not caps:
        return []
    actifs = [i for i, c in enumerate(caps) if (c.get("cible") or {}).get("genre") not in (None, "aucun")
              or any((p.get("poids") or 0) > 0.05 for p in c.get("passants") or [])]
    if not actifs:
        idx = list(range(len(caps)))
    else:
        # premier regard dont on voit le départ (une image dans l'axe avant lui), sinon le premier
        debuts = [i for i in actifs if i > 0 and i - 1 not in actifs]
        d0 = debuts[0] if debuts else actifs[0]
        a = max(0, d0 - 2)
        b = d0
        while b + 1 < len(caps) and (b + 1 in actifs or abs((caps[b].get("tete") or [0])[0]) > 3):
            b += 1
        idx = list(range(a, min(len(caps), b + 2)))
    if len(idx) > N:
        pas = (len(idx) - 1) / (N - 1)
        idx = [idx[round(i * pas)] for i in range(N)]
    return idx


def legende(c):
    cb = c.get("cible") or {}
    g = cb.get("genre") or "aucun"
    t = c.get("tete") or [0, 0]
    y = c.get("yeux") or [0, 0]
    s = f"{'dans l axe' if g == 'aucun' else g} | tête {t[0]:+.0f}° yeux {y[0]:+.0f}°"
    for p in c.get("passants") or []:
        if (p.get("poids") or 0) > 0.05:
            s += f" | passant {p.get('lacet', 0):+.0f}°"
    return s


m = json.loads((DOSSIER / "m3_mesures.json").read_text(encoding="utf-8"))
seqs = m.get("sequences") or {}
bandes = []
for cle, titre in LIGNES:
    s = seqs.get(cle)
    if cle == "pigeon":          # le premier essai où le joueur a regardé l'oiseau
        cle, s = next(((k, v) for k, v in seqs.items() if k.startswith("pigeon") and v.get("joueur_l_a_regarde")), (cle, s))
    if not s:
        continue
    caps = [c for c in s.get("captures") or [] if (DOSSIER / c["image"]).exists()][1:]   # la 1re image précède souvent le placement de la caméra
    idx = choisir(caps)
    bande = Image.new("RGB", (N * TL, TH + 48), (0, 0, 0))
    d = ImageDraw.Draw(bande)
    d.text((6, 4), titre, fill=(255, 230, 0), font=POLICE)
    for k, i in enumerate(idx):
        im = Image.open(DOSSIER / caps[i]["image"]).convert("RGB").resize((TL, TH))
        bande.paste(im, (k * TL, 24))
        d.text((k * TL + 4, TH + 28), legende(caps[i]), fill=(230, 230, 230), font=POLICE)
    bandes.append(bande)

if bandes:
    P = Image.new("RGB", (N * TL, sum(b.height for b in bandes)), (0, 0, 0))
    y = 0
    for b in bandes:
        P.paste(b, (0, y))
        y += b.height
    P.save(DOSSIER / "planche_m3.png")
    print(DOSSIER / "planche_m3.png", P.size)
