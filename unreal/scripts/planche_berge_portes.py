"""Planche de la promenade de la berge et des portes ouvrables (chantier M6) : captures de `jeu_berge_portes.py`.

    python unreal/scripts/planche_berge_portes.py [dossier]
Convertit d'abord les captures PNG du dossier en JPEG (qualité 88, les PNG sont effacés), puis écrit `planche_berge_portes.png` : une ligne
pour la berge (le joueur debout et en marche sur la promenade, accoudé, passants), une ligne par baie (fermée dehors, main, ouverture, ouverte,
passage, ouverte dedans, fermeture, fermée dedans), légendes lues dans `berge_portes_mesures.json`.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "berge_portes"
TL, TH = 400, 225
try:
    POLICE = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 14)
except OSError:
    POLICE = ImageFont.load_default()

for f in DOSSIER.glob("bp_*.png"):
    Image.open(f).convert("RGB").save(f.with_suffix(".jpg"), quality=88)
    f.unlink()
MES = json.loads((DOSSIER / "berge_portes_mesures.json").read_text(encoding="utf-8")) if (DOSSIER / "berge_portes_mesures.json").exists() else {}


def ligne(titre, noms):
    fichiers = [DOSSIER / f"bp_{n}.jpg" for n in noms]
    fichiers = [f for f in fichiers if f.exists()]
    if not fichiers:
        return None
    bande = Image.new("RGB", (8 * TL, TH + 36), (0, 0, 0))
    for i, f in enumerate(fichiers[:8]):
        bande.paste(Image.open(f).convert("RGB").resize((TL, TH)), (i * TL, 36))
    d = ImageDraw.Draw(bande)
    d.text((4, 2), titre[:250], fill=(255, 255, 0), font=POLICE)
    if len(titre) > 250:
        d.text((4, 18), titre[250:500], fill=(255, 255, 0), font=POLICE)
    return bande


lignes = []
b = MES.get("berge_pose", {})
bal = MES.get("balayage_berge", {})
acc = MES.get("accoudee", {})
pb = MES.get("passants_berge", {})
t = (f"berge, sans plancher d'essai : capsule z {b.get('capsule_z')}, pieds {b.get('pieds_z')} ; balayage {bal.get('rayons')} rayons, "
     f"{bal.get('sans_sol_ou_sous_la_rue')} sans sol ; accoudée : {acc.get('etat')}, coudes / lisse {acc.get('coudes_au_dessus_lisse')} cm ; "
     f"passants de la berge {pb.get('n')}, sur la promenade {pb.get('sur_promenade')}, écart pieds-sol max {pb.get('ecart_pieds_sol_max')} cm")
lignes.append(ligne(t, ["berge_debout", "berge_marche", "berge_accoudee", "berge_passants"]))
for nom, r in (MES.get("portes") or {}).items():
    if "erreur" in r:
        continue
    lo = ", ".join(f"{round(x[1] or 0)} deg" for x in r.get("lacets_ouverte", []))
    lf = ", ".join(f"{round(x[1] or 0)} deg" for x in r.get("lacets_fermee", []))
    t = (f"{nom} : fermée dehors > main (écart main-poignée {r.get('main_ecart_cm')} cm) > ouverture > ouverte ({lo}) > passage "
         f"({r.get('passage_cm_au_dela_du_plan')} cm au-delà) > dedans > fermeture > fermée ({lf}) ; rayon à 1 m : fermée "
         f"{(r.get('rayon_fermee') or {}).get('acteur')}, ouverte {(r.get('rayon_ouverte') or {}).get('acteur')}, sur le vantail ouvert "
         f"{(r.get('rayon_sur_vantail_ouvert') or {}).get('acteur')} ; invites « {r.get('invite_dehors')} » / « {r.get('invite_dedans')} »")
    lignes.append(ligne(t, [f"{nom}_{k}" for k in ("1_fermee_dehors", "2_main", "3_ouverture", "4_ouverte_dehors", "5_passage", "6_ouverte_dedans",
                                                    "7_fermeture", "8_fermee_dedans")]))
lignes = [x for x in lignes if x]
if lignes:
    p = Image.new("RGB", (lignes[0].width, sum(x.height for x in lignes)))
    y = 0
    for x in lignes:
        p.paste(x, (0, y))
        y += x.height
    p.save(DOSSIER / "planche_berge_portes.png")
    print("planche :", DOSSIER / "planche_berge_portes.png", p.size)
