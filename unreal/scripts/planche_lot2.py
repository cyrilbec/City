"""Planche du lot 2 de l'évitement (docs/UNREAL.md, « Évitement, lot 2 ») à partir des captures de jeu_lot2.py.

    python unreal/scripts/planche_lot2.py [dossier]      (défaut out/vieux_carre/unreal/captures/lot2)

Écrit <dossier>/planche_lot2.png : une ligne par séquence, ancien comportement puis lot 2, légendes tirées de lot2_mesures_*.json. Les captures
PNG d'origine sont ensuite converties en JPEG (qualité 88) pour tenir moins de place.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "lot2"
L, H = 480, 270
LIGNES = [
    # (les séquences « croise » existent aussi, mais la caméra posée par jeu_lot2.py y tombait dans un mur : mesures seulement)
    ("Croisement sur un trottoir étroit : ancien", "face_0", 4),
    ("Croisement sur un trottoir étroit : lot 2", "face_1", 4),
    ("Voiture et piéton : lot 2 (freine, s'arrête, repart)", "voiture_1", 4),
    ("le joueur sur la voie : ancien (arrêt net du Blueprint)", "joueur_voiture_0", 3),
    ("le joueur sur la voie : lot 2 (ralentit, s'arrête)", "joueur_voiture_1", 3),
    ("Serveur devant le joueur : ancien", "serveur_0", 4),
    ("Serveur devant le joueur : lot 2 (s'écarte ou recule)", "serveur_1", 4),
]


def police(t):
    for nom in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(nom, t)
        except OSError:
            pass
    return ImageFont.load_default()


def image(nom):
    for ext in (".png", ".jpg"):
        f = DOSSIER / f"{nom}{ext}"
        if f.exists():
            return Image.open(f).convert("RGB").resize((L, H), Image.LANCZOS)
    return None


def main():
    mes = {}
    for f in sorted(DOSSIER.glob("lot2_mesures_*.json")):
        mes[f.stem.split("_")[-1]] = json.loads(f.read_text(encoding="utf-8"))
    seqs = {}
    for etiq in ("avant", "apres", "serveur", "serveur2", "paires"):
        for k, v in mes.get(etiq, {}).get("sequences", {}).items():
            seqs[k] = v
    lignes = []
    for titre, cle, n in LIGNES:
        ims = [image(f"lot2_{cle}_{k}") for k in range(n)]
        if any(ims):
            s = seqs.get(cle, {})
            leg = [c.get("distance_cm") or c.get("dist_joueur") or c.get("avant_cm") or c.get("gap_cm") for c in s.get("captures", [])]
            res = {k: s.get(k) for k in ("distance_min_cm", "debut_ecart_cm", "dist_min_cm", "arret_a_cm", "deceleration_max_cm_s2", "arret", "reculs", "ecart_max") if s.get(k) is not None}
            lignes.append((titre, ims, leg, res))
    bourbon = [image(f"lot2_bourbon_{e}_{k}") for e in ("avant", "apres") for k in range(2)]
    if any(bourbon):
        dens = [mes.get(e, {}).get("densite", {}).get("a_moins_de_30_m") for e in ("avant", "apres")]
        lignes.append((f"Rue Bourbon, avant / après la densité (marcheurs à moins de 30 m, trois points : {dens[0]} / {dens[1]})", bourbon, ["avant", "avant", "après", "après"], {}))
    f1, f2 = police(22), police(16)
    planche = Image.new("RGB", (4 * L + 50, len(lignes) * (H + 60) + 20), (24, 24, 24))
    d = ImageDraw.Draw(planche)
    y = 10
    for titre, ims, leg, res in lignes:
        d.text((12, y), titre + ("   " + json.dumps(res, ensure_ascii=False) if res else ""), fill=(235, 235, 235), font=f1)
        for i, im in enumerate(ims):
            x = 10 + i * (L + 10)
            if im is not None:
                planche.paste(im, (x, y + 32))
            if i < len(leg) and leg[i] is not None:
                d.text((x + 6, y + 36), str(leg[i]) + ("" if isinstance(leg[i], str) else " cm"), fill=(255, 230, 80), font=f2)
        y += H + 60
    sortie = DOSSIER / "planche_lot2.png"
    planche.save(sortie)
    print(sortie)
    for f in DOSSIER.glob("lot2_*.png"):
        Image.open(f).convert("RGB").save(f.with_suffix(".jpg"), quality=88)
        f.unlink()


if __name__ == "__main__":
    main()
