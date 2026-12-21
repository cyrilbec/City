"""Planche du chantier M1 (posture de Camille) : images de `jeu_heros.py` (VC_PLANCHE=m1) avant / après, même cadrage, recadrées sur le personnage.

    python unreal/scripts/planche_m1.py [dossier] [étiquettes séparées par des virgules, défaut avant,apres]
Écrit planche_m1.png dans le dossier (défaut out/vieux_carre/unreal/captures/m1_posture), avec l'écart des chevilles lu dans heros_mesures_<étiquette>.json.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "m1_posture"
ETIQS = (sys.argv[2] if len(sys.argv) > 2 else "avant,apres").split(",")
VUES = [("m1_repos_face", "repos, face", "repos_m1"), ("m1_repos_profil", "repos, profil", "repos_m1"), ("m1_repos_pieds", "repos, pieds", "repos_m1"),
        ("m1_marche_face_1", "marche, face", "marche_m1f"), ("m1_marche_face_3", "marche, face (+0,5 s)", "marche_m1f"),
        ("m1_marche_profil_0", "marche, profil", "marche_m1p"), ("m1_marche_profil_5", "marche, profil (+1,25 s)", "marche_m1p"),
        ("m1_arret_face", "arrêt (4 s)", "arret_m1b")]
L, H = 560, 900                      # recadrage centré (le personnage est au milieu de l'image 1600 x 900)


def mesures(etiq):
    f = DOSSIER / f"heros_mesures_{etiq}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def legende(m, seg):
    s = m.get(seg) or {}
    e = (s.get("ecart_chevilles_cm") or {}).get("moyen")
    t = f"chevilles {e} cm" if e is not None else ""
    if s.get("largeur_du_pas_cm") is not None:
        t += f", pas {s['largeur_du_pas_cm']} cm"
    return t


cols = []
for etiq in ETIQS:
    m = mesures(etiq)
    ims = []
    for nom, titre, seg in VUES:
        f = DOSSIER / f"heros_{nom}_{etiq}.png"
        if f.exists():
            im = Image.open(f).convert("RGB")
            x0 = (im.width - L) // 2
            im = im.crop((x0, 0, x0 + L, H))
        else:
            im = Image.new("RGB", (L, H), (40, 40, 40))
        im = im.resize((L // 2, H // 2))
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, L // 2, 30), fill=(0, 0, 0))
        d.text((4, 2), f"{etiq} : {titre}", fill=(255, 255, 0))
        d.text((4, 16), legende(m, seg), fill=(255, 255, 255))
        ims.append(im)
    cols.append(ims)
planche = Image.new("RGB", (len(VUES) * L // 2, len(cols) * H // 2), (0, 0, 0))
for j, ims in enumerate(cols):
    for i, im in enumerate(ims):
        planche.paste(im, (i * L // 2, j * H // 2))
sortie = DOSSIER / "planche_m1.png"
planche.save(sortie)
print(sortie)
