"""Planche du lot 3 du quartier vivant (docs/UNREAL.md, « Quartier vivant, lot 3 ») à partir des captures de jeu_lot3.py.

    python unreal/scripts/planche_lot3.py [dossier]      (défaut out/vieux_carre/unreal/captures/lot3)

Écrit <dossier>/planche_lot3.png : une ligne par séquence, comportement de M7 puis lot 3, légendes tirées de lot3_mesures.json. Les vues
ratées (caméra dans un mur, scène vide), relevées à l'oeil, sont dans EXCLUES : elles ne sont pas montrées. Les captures PNG d'origine sont
ensuite converties en JPEG (qualité 88).
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "lot3"
L, H = 480, 270
EXCLUES = {"balayeur_lot3_1"}          # 21/12 : un pilier de la galerie cache le quart droit et la brosse
LIGNES = [
    ("Hochement de tête : M7 (avant, au plus bas) puis lot 3 (avant, au plus bas)", ["hoche_m7_0", "hoche_m7_1", "hoche_lot3_0", "hoche_lot3_1"]),
    ("Groupe de trois arrêté : M7 (2 images) puis lot 3, cercle ouvert (2 images)", ["groupe_m7_1", "groupe_m7_2", "groupe_lot3_1", "groupe_lot3_2"]),
    ("Livreur, M7 : chargement (pile qui sort du véhicule), poussée, livraison (pile qui entre par la porte), retour", ["livreur_m7_0", "livreur_m7_1", "livreur_m7_2", "livreur_m7_3"]),
    ("Livreur, lot 3 : la pile reste sur le diable, l'essieu s'arrête à 45 cm de la porte", ["livreur_lot3_0", "livreur_lot3_1", "livreur_lot3_2", "livreur_lot3_3"]),
    ("Second balayeur (lot 3, trottoir d'une autre rue que Bourbon) : balayage, chariot", ["balayeur_lot3_0", "balayeur_lot3_1", "balayeur_lot3_2"]),
]


def police(t):
    for nom in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(nom, t)
        except OSError:
            pass
    return ImageFont.load_default()


def image(nom):
    if nom in EXCLUES:
        return None
    for ext in (".png", ".jpg"):
        f = DOSSIER / f"lot3_{nom}{ext}"
        if f.exists():
            return Image.open(f).convert("RGB").resize((L, H), Image.LANCZOS)
    return None


def legendes(mes):
    s = mes.get("sequences", {})
    leg = {}
    h = s.get("hoche", {})
    for p in ("m7", "lot3"):
        m = h.get(p) or {}
        if m:
            leg[f"hoche_{p}_1"] = (f"yeux {m.get('yeux_descente_cm'):.1f} cm plus bas, {m.get('yeux_avancee_cm'):.1f} cm en avant ; "
                                   f"épaules : {m.get('epaules_avancee_cm'):.1f} cm en avant")
    g = s.get("groupe", {}).get("passes", {})
    for p in ("m7", "lot3"):
        a = (g.get(p) or {}).get("angles_fin_arret")
        if a:
            for k in (1, 2):
                leg[f"groupe_{p}_{k}"] = "angles " + ", ".join(f"{x:.0f}°" for x in a)
    lv = s.get("livreur", {}).get("passes", {})
    for p in ("m7", "lot3"):
        m = lv.get(p) or {}
        if m:
            leg[f"livreur_{p}_0"] = f"pile au flanc : {m.get('pile_min_au_flanc_cm')} cm"
            leg[f"livreur_{p}_2"] = f"pile / porte : {m.get('pile_min_a_la_porte_cm')} cm"
    return leg


def main():
    f = DOSSIER / "lot3_mesures.json"
    mes = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    leg = legendes(mes)
    lignes = []
    for titre, noms in LIGNES:
        ims = [image(n) for n in noms]
        if any(ims):
            lignes.append((titre, [(n, im) for n, im in zip(noms, ims) if im is not None]))
    sal = mes.get("sequences", {}).get("saluts", {}).get("passes", {})
    pro = mes.get("sequences", {}).get("promenade", {})
    f1, f2 = police(22), police(15)
    haut_texte = 70
    planche = Image.new("RGB", (4 * L + 50, len(lignes) * (H + 50) + haut_texte + 20), (24, 24, 24))
    d = ImageDraw.Draw(planche)
    t = []
    for p in ("m7", "lot3"):
        r = (sal.get(p) or {}).get("resume")
        if r:
            t.append(f"{p} : saluts {r['hochements'] + r['signes']}/{r['croisements']} croisements préparés ({r['taux_salut']:.0%})")
        q = pro.get(p)
        if q:
            t.append(f"promenade {p} : {(q.get('hochements') or 0) + (q.get('signes') or 0)} saluts / {q.get('croisements')} croisements")
    d.text((12, 12), "Lot 3 du quartier vivant — " + " ; ".join(t), fill=(235, 235, 235), font=f1)
    y = haut_texte
    for titre, ims in lignes:
        d.text((12, y), titre, fill=(235, 235, 235), font=f1)
        for i, (n, im) in enumerate(ims):
            x = 10 + i * (L + 10)
            planche.paste(im, (x, y + 30))
            if n in leg:
                d.rectangle((x, y + 30, x + L, y + 54), fill=(0, 0, 0))
                d.text((x + 6, y + 33), leg[n], fill=(255, 230, 80), font=f2)
        y += H + 50
    sortie = DOSSIER / "planche_lot3.png"
    planche.save(sortie)
    print(sortie)
    for f in DOSSIER.glob("lot3_*.png"):
        Image.open(f).convert("RGB").save(f.with_suffix(".jpg"), quality=88)
        f.unlink()


if __name__ == "__main__":
    main()
