"""Captures des points de vue numérotés de la montagne (Data/montagne/vues.json) et planche de contact, pour comparer les itérations.

    python tools/montagne_essai.py v1                         # toutes les vues, 2560x1072, dans out/montagne/essais/v1
    python tools/montagne_essai.py v1b --vues 01,04,11        # quelques vues
    python tools/montagne_essai.py v1 --planche               # refaire seulement la planche
    python tools/montagne_essai.py aller --aller              # aller depuis le Vieux Carré et retour (captures aller_*.png)

Prend les deux verrous (out/verrous) et les rend ; --verrous-pris si l'appelant les tient déjà."""
import argparse
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commun.chemins import EDITEUR      # noqa: E402

RACINE = Path(__file__).resolve().parents[1]
PROJET = RACINE / "unreal" / "VieuxCarre" / "VieuxCarre.uproject"
VERROUS = RACINE / "out" / "verrous"


def planche(d, cols=3, larg=860):
    from PIL import Image, ImageDraw, ImageFont
    fs = sorted(f for f in d.glob("*.png") if f.name != "planche.png")
    if not fs:
        print("aucune capture dans", d)
        return
    w0, h0 = Image.open(fs[0]).size
    h = larg * h0 // w0
    im = Image.new("RGB", (cols * larg, ((len(fs) + cols - 1) // cols) * h), (0, 0, 0))
    police = ImageFont.truetype("arial.ttf", 22)
    for i, f in enumerate(fs):
        x, y = i % cols * larg, i // cols * h
        im.paste(Image.open(f).convert("RGB").resize((larg, h), Image.LANCZOS), (x, y))
        dr = ImageDraw.Draw(im)
        dr.text((x + 9, y + 7), f.stem, font=police, fill=(0, 0, 0))
        dr.text((x + 8, y + 6), f.stem, font=police, fill=(255, 255, 255))
    im.save(d / "planche.jpg", quality=90)
    print("planche :", d / "planche.jpg")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("nom")
    p.add_argument("--vues", default="")
    p.add_argument("--res", default="2560x1072")
    p.add_argument("--planche", action="store_true")
    p.add_argument("--aller", action="store_true")
    p.add_argument("--verrous-pris", action="store_true")
    p.add_argument("--plus", default="", help="arguments ajoutés à la ligne de commande du jeu")
    a = p.parse_args()
    d = RACINE / "out" / "montagne" / "essais" / a.nom
    d.mkdir(parents=True, exist_ok=True)
    if a.planche:
        return planche(d)
    pris = []
    if not a.verrous_pris:
        while True:
            try:
                (VERROUS / "verrou_ue").mkdir(parents=True)
                try:
                    (VERROUS / "verrou").mkdir()
                    pris = [VERROUS / "verrou", VERROUS / "verrou_ue"]
                    break
                except FileExistsError:
                    (VERROUS / "verrou_ue").rmdir()
            except FileExistsError:
                pass
            time.sleep(10)
    try:
        w, h = a.res.split("x")
        base = [str(EDITEUR), str(PROJET)]
        if a.aller:
            cmd = base + ["/Game/Ville/L_VieuxCarre", "-game", f"-VCMontagneAller={d.as_posix()}", "-VCSansHistoires"]
        else:
            cmd = base + ["/Game/Montagne/L_Montagne", "-game", "-VCSansMenu", "-VCSansHistoires", f"-VCMontagneEssai={d.as_posix()}"]
            if a.vues:
                cmd.append(f"-VCMontagneVues={a.vues}")
        cmd += ["-RenderOffScreen", "-windowed", f"-ResX={w}", f"-ResY={h}", "-ForceRes", "-nosplash", "-unattended", "-NoSound", f"-abslog={(d / 'jeu.log').as_posix()}"] + a.plus.split()
        t0 = time.time()
        try:
            r = subprocess.run(cmd, timeout=1800).returncode
        except subprocess.TimeoutExpired:
            r = "délai dépassé (jeu arrêté)"
        print("jeu fini :", r, f"{time.time() - t0:.0f} s")
    finally:
        for q in pris:
            q.rmdir()
    log = (d / "jeu.log").read_text(encoding="utf-8", errors="replace") if (d / "jeu.log").exists() else ""
    for ligne in log.splitlines():
        if any(k in ligne for k in ("LogVCMont", "Fatal", "Assertion failed", "Out of video memory", "Failed to compile Material")):
            print(ligne[:220])
    if (d / "mesures.txt").exists():
        print((d / "mesures.txt").read_text(encoding="utf-8"))
    planche(d)


if __name__ == "__main__":
    sys.exit(main())
