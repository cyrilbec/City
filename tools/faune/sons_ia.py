"""Génère les sons des bêtes avec le générateur local MOSS-SoundEffect v2.0, d'après data/faune/sons.json (écrit par sons.py).
Lancé le 26/12/2026. Même principe que tools/armes_sons_ia.py.

    assets/generateur_sons/venv/Scripts/python.exe tools/faune/sons_ia.py [motif,motif*] [--pas 100] [--prises N] [--liste]

Se sert de la carte graphique : ni pendant une session Unreal, ni pendant une autre génération. Écrit assets/sons/faune/<id>_<k>.wav ; rien n'est refait."""
import argparse
import fnmatch
import json
import os
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
GEN = RACINE / "assets" / "generateur_sons"
SORTIE = RACINE / "assets" / "sons" / "faune"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("motifs", nargs="?", default="*", help="motifs sur les identifiants, ex. faune_poule_*")
    ap.add_argument("--prises", type=int, default=0, help="0 : le nombre de variantes du catalogue")
    ap.add_argument("--pas", type=int, default=100)
    ap.add_argument("--graine", type=int, default=0, help="décalage de la graine, pour refaire une prise ratée")
    ap.add_argument("--liste", action="store_true", help="afficher les sons choisis sans rien générer")
    o = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    sons = json.loads((RACINE / "data" / "faune" / "sons.json").read_text(encoding="utf-8"))["sons"]
    motifs = o.motifs.split(",")
    noms = list(dict.fromkeys(n for m in motifs for n in sons if fnmatch.fnmatch(n, m)))          # dans l'ordre des motifs : les plus entendus d'abord
    if o.liste:
        for n in noms:
            print(f"{n:48s} {sons[n]['duree_s']:>4} s x{sons[n]['variantes']}  {sons[n]['prompt']}")
        print(len(noms), "sons,", sum(sons[n]["variantes"] for n in noms), "prises")
        return
    os.environ.setdefault("TORCHDYNAMO_DISABLE", "1")
    os.environ["HF_HUB_OFFLINE"] = "1"
    sys.path.insert(0, str(GEN))
    import numpy as np
    import soundfile as sf
    import torch
    from moss_soundeffect_v2 import MossSoundEffectPipeline
    t0 = time.time()
    pipe = MossSoundEffectPipeline.from_pretrained(str(GEN / "modele"), torch_dtype=torch.bfloat16, device="cuda")
    parties = [n for n in ("text_encoder", "dit", "vae") if getattr(pipe.engine, n, None) is not None]

    def place(voulues):                    # une seule partie du modèle à la fois sur la carte (voir tools/generer_sons.py)
        for n in parties:
            if n not in voulues:
                getattr(pipe.engine, n).to("cpu")
        torch.cuda.empty_cache()
        for n in parties:
            if n in voulues:
                getattr(pipe.engine, n).to("cuda")
    pipe.engine.load_models_to_device = place
    print(f"modèle chargé en {time.time() - t0:.0f} s, {len(noms)} sons", flush=True)
    SORTIE.mkdir(parents=True, exist_ok=True)
    for nom in noms:
        s = sons[nom]
        for k in range(o.prises or s["variantes"]):
            f = SORTIE / f"{nom}_{k}.wav"
            if f.exists():
                continue
            for essai in range(o.graine, o.graine + 3):
                t = time.time()
                x = pipe(prompt=s["prompt"], seconds=s["duree_s"], seed=1920 + 17 * k + 1009 * essai, num_inference_steps=o.pas, negative_prompt=s["negatif"], progress_bar_cmd=lambda i: i)
                x = np.nan_to_num(x.float().cpu().numpy().reshape(-1))
                x *= min(1.0, 0.89 / (abs(x).max() + 1e-9))
                n = int(pipe.sample_rate * .05)          # muette : crête < 0,02 ou 50 ms les plus forts < 0,006
                fort = max(np.sqrt(np.mean(x[i:i + n] ** 2)) for i in range(0, max(1, len(x) - n + 1), n))
                if abs(x).max() >= .02 and fort >= .006:
                    sf.write(f, x, pipe.sample_rate, subtype="PCM_16")
                    print(f.stem, f"{time.time() - t:.0f} s", flush=True)
                    break
                print(f.stem, "muette, rejetée (essai", essai - o.graine + 1, ")", flush=True)
            else:
                print(f.stem, "abandonnée après 3 essais", flush=True)
                break          # le jeu lit les variantes à la suite : pas de trou dans les numéros


if __name__ == "__main__":
    main()
