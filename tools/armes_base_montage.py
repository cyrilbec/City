"""Montages du pilote : `python tools/armes_base_montage.py unreal` (images du moteur) ou `compare` (GIF geste actuel | base Unreal)."""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

DOSSIER = Path(__file__).resolve().parent.parent / "out" / "pilote_carabine"
try:
    POLICE = ImageFont.truetype("arial.ttf", 18)
except OSError:
    POLICE = ImageFont.load_default()


def unreal():
    fichiers = sorted((DOSSIER / "captures").glob("*.png"))
    vues = ["profil", "trois_quarts", "gros_plan"]
    choix = sorted({(f.stem.split("__")[0], f.stem.split("__")[2]) for f in fichiers}, key=lambda c: (["visee", "tirer", "recharger", "marche"].index(c[0]), c[1]))
    c = 330
    planche = Image.new("RGB", (c * 7, c * len(vues) * 2), "black")
    d = ImageDraw.Draw(planche)
    for i, (geste, k) in enumerate(choix[:14]):
        for y, vue in enumerate(vues):
            x, yy = (i % 7) * c, (i // 7 * len(vues) + y) * c
            im = Image.open(DOSSIER / "captures" / f"{geste}__{vue}__{k}.png").convert("RGB")
            planche.paste(im.resize((c, c)), (x, yy))
            d.text((x + 6, yy + 4), f"{geste} {int(k)}", fill="yellow", font=POLICE)
    planche.save(DOSSIER / "unreal.png")
    print(DOSSIER / "unreal.png", planche.size)


def compare(passe):
    """À gauche le geste fabriqué par script, à droite la base Unreal, chacun à sa vraie durée, à 15 images par seconde."""
    actuel = DOSSIER / "actuel" / "film" / "carabine_levier"
    video = DOSSIER / "passes" / f"p{passe}" / "video"
    with open(DOSSIER.parent.parent / "data" / "armes" / "gestes.json", encoding="utf-8") as fh:
        gestes = {g["id"]: g for g in json.load(fh)["armes"]["carabine_levier"]}
    cote, fond = 420, (60, 60, 62)
    for nom, anciens in (("visee", ["visee"]), ("tirer", ["tirer", "rearmer_en_joue"]), ("recharger", []), ("marche", [])):
        gauche = []                                             # (début, durée, images)
        debut = 0.0
        for a in anciens:
            images = sorted(actuel.glob(f"{a}__droite__*.png"))
            gauche.append((debut, gestes[a]["duree_s"], images))
            debut += gestes[a]["duree_s"]
        droite = sorted(video.glob(f"{nom}__trois_quarts__*.png"))
        gros = sorted(video.glob(f"{nom}__gros_plan__*.png"))
        duree = max(len(droite) / 30, debut)
        if nom == "visee":
            duree = 3.0
        if nom == "marche":
            droite, gros = droite[:-1] * 2, gros[:-1] * 2                  # deux boucles
            duree = len(droite) / 30
        sortie = []
        for i in range(int(duree * 15)):
            t = i / 15
            vignettes = []
            if gauche:
                d0, d, images = next((g for g in reversed(gauche) if t >= g[0]), gauche[0])
                u = min(max((t - d0) / d, 0), 1)
                vignettes.append(("par script (actuel)", Image.open(images[round(u * (len(images) - 1))])))
            k = min(int(t * 30), len(droite) - 1)
            vignettes.append(("base Unreal (pilote)", Image.open(droite[k])))
            vignettes.append(("gros plan (pilote)", Image.open(gros[k])))
            im = Image.new("RGB", (cote * 3, cote), fond)
            dessin = ImageDraw.Draw(im)
            x = 0 if gauche else 1
            if not gauche:
                manque = {"recharger": "de chargement de cartouches", "marche": "de marche"}[nom]
                dessin.text((20, 20), f"Pas {manque}\ndans les gestes actuels", fill="white", font=POLICE)
            for titre, v in vignettes:
                im.paste(v.convert("RGB").resize((cote, cote)), (x * cote, 0))
                dessin.text((x * cote + 8, 8), titre, fill="yellow", font=POLICE)
                x += 1
            sortie.append(im.convert("P", palette=Image.ADAPTIVE, colors=96))
        sortie[0].save(DOSSIER / f"compare_{nom}.gif", save_all=True, append_images=sortie[1:], duration=67, loop=0, optimize=True)
        print(DOSSIER / f"compare_{nom}.gif", len(sortie))


if __name__ == "__main__":
    unreal() if sys.argv[1] == "unreal" else compare(int(sys.argv[2]))
