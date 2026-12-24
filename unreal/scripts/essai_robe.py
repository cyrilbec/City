"""Lance le banc d'essai de la robe (`jeu_robe.py`) et dépouille ses images. Python ordinaire (Pillow, numpy).

    python unreal/scripts/essai_robe.py <nom> [--variantes a=CA_Robe2,b=CA_...] [--segments marche,course] [--vues]
    python unreal/scripts/essai_robe.py <nom> --depouille        # tableau seul
Prend et rend les deux verrous (comme perf.py). Sorties : out/camille/essais/<nom>/ : `releves.json`, `bilan.json`, `pires_<variante>.png`, `vues_<variante>.png`."""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
from perf import EDITEUR, PROJET, RACINE, Verrous

ICI = Path(__file__).parent


def mesure(f, r, largeur):
    """Surface (cm²) de peau encadrée, dans la même colonne, par l'ENDROIT du tissu juste au-dessus et juste au-dessous, sous la taille. L'envers (bleu pur, matériau témoin de `jeu_robe.py`)
    au-dessous veut dire que la jambe est vue sous l'ourlet : ce n'est pas une traversée. Avec les vues éclairées (matériau réel), envers et endroit se confondent et la mesure surestime."""
    a = np.asarray(Image.open(f).convert("RGB")).astype(np.int16)
    n = a.shape[0]
    cm = largeur / n
    envers = (a[..., 2] > 80) & (a[..., 2] > a[..., 1] * 2.5) & (a[..., 2] > a[..., 0] * 2.5)
    tissu = (a[..., 1] > a[..., 0] * 1.3 + 8) & ~envers
    peau = (a[..., 0] > a[..., 1] * 1.15 + 6) & ~envers
    code = np.where(tissu, 1, np.where(peau, 0, 2))
    haut, bas = np.full(n, 2), np.full(n, 2)
    H, B = np.empty((n, n), int), np.empty((n, n), int)
    for y in range(n):
        haut = np.where(code[y] > 0, code[y], haut)
        H[y] = haut
        z = n - 1 - y
        bas = np.where(code[z] > 0, code[z], bas)
        B[z] = bas
    m = (code == 0) & (H == 1) & (B == 1) & (a[..., 0] < 150)      # les sandales, claires, ne comptent pas
    m[:int(n / 2 - (r["bassin"] + 14) / cm)] = False
    return float(m.sum() * cm * cm), m


def depouille(d):
    j = json.loads((d / "releves.json").read_text(encoding="utf-8"))
    bilan, pires = {}, {}
    for r in j["releves"]:
        for v in "dgfa":
            f = d / f"m_{r['var']}_{r['seg']}_{r['n']:03d}_{v}.png"
            if not f.exists():
                continue
            s, _ = mesure(f, r, j["largeur_cm"])
            bilan.setdefault(r["var"], {}).setdefault(r["seg"], []).append(s)
            pires.setdefault(r["var"], []).append((s, f, r["seg"]))
    ts = sorted(d.glob("t_*_dos.png"), key=lambda f: f.stat().st_mtime)
    if ts:
        pl = Image.new("RGB", (400 * len(ts), 514 * 3))
        for k, f in enumerate(ts):
            for i, n in enumerate(("dos", "tq", "face")):
                pl.paste(Image.open(str(f).replace("_dos.png", f"_{n}.png")).convert("RGB").resize((400, 514)), (400 * k, 514 * i))
            ImageDraw.Draw(pl).text((400 * k + 5, 5), f.stem, fill="yellow")
        pl.save(d / "tetes.png")
    segs = list(dict.fromkeys(r["seg"] for r in j["releves"]))
    print(f"{'peau au travers (cm²)':20}" + "".join(f"{v:>30}" for v in bilan))
    print(f"{'':20}" + f"{'moy    max  % vues>1cm²':>30}" * len(bilan))
    res = {}
    for s in segs + ["TOUT"]:
        ligne = f"{s:20}"
        for v, b in bilan.items():
            x = np.array(b.get(s, []) if s != "TOUT" else sum(b.values(), []))
            if len(x):
                res.setdefault(v, {})[s] = [round(float(x.mean()), 2), round(float(x.max()), 1), round(float((x > 1).mean() * 100), 1), len(x)]
                ligne += f"{x.mean():14.2f}{x.max():8.1f}{(x > 1).mean() * 100:8.1f}"
        print(ligne)
    (d / "bilan.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for v, l in pires.items():
        l.sort(key=lambda x: -x[0])
        pl = Image.new("RGB", (400 * 6, 420 * 2))
        dr = ImageDraw.Draw(pl)
        for k, (s, f, seg) in enumerate(l[:12]):
            pl.paste(Image.open(f).convert("RGB"), (400 * (k % 6), 420 * (k // 6) + 20))
            dr.text((400 * (k % 6) + 4, 420 * (k // 6) + 4), f"{f.stem} {s:.1f} cm2", fill="white")
        pl.save(d / f"pires_{v}.png")
        vs = sorted(d.glob(f"v_{v}_*_cote.png"), key=lambda f: f.stat().st_mtime)
        if vs:
            pl = Image.new("RGB", (350 * len(vs), 450 * 3))
            for k, f in enumerate(vs):
                for i, n in enumerate(("cote", "tq", "dos")):
                    g = Path(str(f).replace("_cote.png", f"_{n}.png"))
                    if g.exists():
                        pl.paste(Image.open(g).convert("RGB").resize((350, 450)), (350 * k, 450 * i))
                ImageDraw.Draw(pl).text((350 * k + 5, 5), f.stem[2:-5], fill="yellow")
            pl.save(d / f"vues_{v}.png")


def montage(base, nom, essais):
    """Deux essais filmés, image par image, côte à côte, avec le nom du mouvement."""
    import imageio_ffmpeg
    from PIL import ImageFont
    titres = {"film_actuelle": "Jupe actuelle du jeu", "film_nouvelle": "Nouvelle jupe"}
    gros, petit = ImageFont.truetype("arialbd.ttf", 34), ImageFont.truetype("arial.ttf", 30)
    noms = [json.loads((base / e / "film.json").read_text(encoding="utf-8")) for e in essais]
    n = min(map(len, noms))
    print(essais, "images :", [len(x) for x in noms])
    f = base / f"{nom}.mp4"
    g = imageio_ffmpeg.write_frames(str(f), (1920, 1080), fps=30, codec="libx264", quality=None, bitrate="9M", pix_fmt_out="yuv420p", macro_block_size=8, output_params=["-movflags", "+faststart"])
    g.send(None)
    for k in range(4, n):                                    # les premières images attendent la lumière
        im = Image.new("RGB", (1920, 1080))
        dr = ImageDraw.Draw(im)
        for c, e in enumerate(essais):
            im.paste(Image.open(base / e / f"f_{k:04d}.png").convert("RGB").resize((958, 1080)), (962 * c, 0))
            dr.text((962 * c + 28, 24), titres.get(e, e), font=gros, fill="white", stroke_width=3, stroke_fill="black")
        dr.text((960, 1030), noms[0][k], font=petit, fill="white", stroke_width=3, stroke_fill="black", anchor="mm")
        g.send(im.tobytes())
    g.close()
    print(f, round(f.stat().st_size / 1e6, 1), "Mo,", round(n / 30, 1), "s")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("nom")
    p.add_argument("--variantes")
    p.add_argument("--segments")
    p.add_argument("--vues", action="store_true")
    p.add_argument("--cheveux", help="nom:mélanine:rougeur,... : têtes de près (tetes.png)")
    p.add_argument("--depouille", action="store_true")
    p.add_argument("--film", action="store_true", help="parcours filmé (f_*.png, film.json), une variante ; montage : --montage")
    p.add_argument("--montage", nargs=2, metavar=("GAUCHE", "DROITE"), help="assemble deux essais filmés côte à côte en <nom>.mp4 (imageio-ffmpeg)")
    p.add_argument("--limite", type=int, default=290)
    a = p.parse_args()
    d = RACINE / "out" / "camille" / "essais" / a.nom
    if a.montage:
        return montage(d.parent, a.nom, a.montage)
    d.mkdir(parents=True, exist_ok=True)
    if not a.depouille:
        for f in d.glob("*.png"):
            f.unlink()
        env = {**os.environ, "VC_SORTIE": d.as_posix(), "VC_VUES": "1" if a.vues or a.film else "0", **({"VC_FILM": "1"} if a.film else {})}
        if a.variantes:
            env["VC_VARIANTES"] = a.variantes
        if a.segments:
            env["VC_SEGMENTS"] = a.segments
        if a.cheveux:
            env["VC_CHEVEUX"] = a.cheveux
        cmd = [str(EDITEUR), str(PROJET), "/Engine/Maps/Entry", "-RenderOffScreen", "-unattended", "-nosplash", "-NoSound", "-NoLoadingScreen", "-UseFixedTimeStep", "-FPS=60" if a.film else "-FPS=40", "-ResX=640", "-ResY=360",
               "-DisablePlugins=VCMenu,VCReglages,VCMeteo", f"-abslog={(d / 'editeur.log').as_posix()}", f"-ExecCmds=py {(ICI / 'jeu_robe.py').as_posix()}"]
        with Verrous():
            t = time.time()
            pr = subprocess.Popen(cmd, env=env)
            while pr.poll() is None and time.time() - t < a.limite:
                time.sleep(1)
            if pr.poll() is None:
                pr.kill()                                     # seulement l'éditeur lancé ici
                print("ARRÊTÉ après", a.limite, "s")
            print("durée", round(time.time() - t), "s")
        for l in (d / "editeur.log").read_text(encoding="utf-8", errors="replace").splitlines():
            if "[jeu_robe]" in l and "Display: LogPython" not in l:
                print(l[l.index("[jeu_robe]"):][:700])
    if not a.film:
        depouille(d)


if __name__ == "__main__":
    main()
