"""Sons des armes tirés du générateur local MOSS-SoundEffect v2.0, d'après les descriptions de `data/armes/sons.json` (produit par
`tools/armes_generer.py`, textes dans `blender/armes_sons.py`).

    assets/generateur_sons/venv/Scripts/python.exe tools/armes_sons_ia.py [id,id... | motif*] [--prises 3] [--pas 100] [--liste] [--cpu] [--objets]

Se sert de la carte graphique : ni pendant une session Unreal, ni pendant la fabrication des armes, sauf avec --cpu
(processeur seul, plusieurs minutes par prise, environ 16 Go de mémoire vive). Écrit assets/sons/armes/<id>_<k>.wav (rien n'est refait).
Avec --objets : les sons des objets (data/modeles/sons_objets.json, écrit par tools/objets_sons.py), vers assets/sons/objets/."""
import argparse
import contextlib
import fnmatch
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEN = ROOT / "assets" / "generateur_sons"
SORTIE = ROOT / "assets" / "sons" / "armes"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("liste", nargs="?", default="")
    ap.add_argument("--prises", type=int, default=3)
    ap.add_argument("--pas", type=int, default=100)
    ap.add_argument("--liste", dest="montrer", action="store_true", help="afficher les sons choisis sans rien générer")
    ap.add_argument("--cpu", action="store_true", help="processeur seul, sans toucher à la carte graphique")
    ap.add_argument("--objets", action="store_true", help="les sons des objets au lieu de ceux des armes")
    o = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    catalogue, sortie = (("modeles/sons_objets.json", SORTIE.parent / "objets") if o.objets else ("armes/sons.json", SORTIE))
    sons = json.loads((ROOT / "data" / catalogue).read_text(encoding="utf-8"))["sons"]
    motifs = o.liste.split(",") if o.liste else ["*"]
    noms = [n for n in sons if any(fnmatch.fnmatch(n, m) for m in motifs)]
    if o.montrer:
        for n in noms:
            print(f"{n:45s} {sons[n]['duree_s']:>4} s  {sons[n]['prompt']}")
        print(len(noms), "sons")
        return
    os.environ.setdefault("TORCHDYNAMO_DISABLE", "1")
    os.environ["HF_HUB_OFFLINE"] = "1"
    if o.cpu:
        os.environ["CUDA_VISIBLE_DEVICES"] = ""
        if os.name == "nt":                # priorité inférieure à la normale : Unreal passe devant
            import ctypes
            k32 = ctypes.windll.kernel32
            k32.GetCurrentProcess.restype = ctypes.c_void_p
            k32.SetPriorityClass(ctypes.c_void_p(k32.GetCurrentProcess()), 0x4000)
    sys.path.insert(0, str(GEN))
    import numpy as np
    import soundfile as sf
    import torch
    from moss_soundeffect_v2 import MossSoundEffectPipeline
    t0 = time.time()
    if o.cpu:                              # 16 bits très lent sur processeur, et le modèle l'impose par autocast
        torch.autocast = lambda *a, **k: contextlib.nullcontext()
    pipe = MossSoundEffectPipeline.from_pretrained(str(GEN / "modele"), torch_dtype=torch.float32 if o.cpu else torch.bfloat16, device="cpu" if o.cpu else "cuda")
    parties = [n for n in ("text_encoder", "dit", "vae") if getattr(pipe.engine, n, None) is not None]

    def place(voulues):                    # une seule partie du modèle à la fois sur la carte (voir generer_sons.py)
        for n in parties:
            if n not in voulues:
                getattr(pipe.engine, n).to("cpu")
        torch.cuda.empty_cache()
        for n in parties:
            if n in voulues:
                getattr(pipe.engine, n).to("cuda")
    pipe.engine.load_models_to_device = (lambda voulues: None) if o.cpu else place

    def suivi(etapes):                     # sur processeur, une ligne toutes les 5 étapes
        t = time.time()
        for i, e in enumerate(etapes):
            yield e
            if o.cpu and (i == 0 or (i + 1) % 5 == 0):
                print(f"  étape {i + 1}/{o.pas}, {(time.time() - t) / (i + 1):.0f} s par étape", flush=True)
    print(f"modèle chargé en {time.time() - t0:.0f} s, {len(noms)} sons", flush=True)
    sortie.mkdir(parents=True, exist_ok=True)
    for nom in noms:
        s = sons[nom]
        for k in range(o.prises):
            f = sortie / f"{nom}_{k}.wav"
            if f.exists():
                continue
            t = time.time()
            x = pipe(prompt=s["prompt"], seconds=s["duree_s"], seed=1920 + 17 * k, num_inference_steps=o.pas, negative_prompt=s["negatif"], progress_bar_cmd=suivi)
            x = np.nan_to_num(x.float().cpu().numpy().reshape(-1))
            x *= min(1.0, 0.89 / (abs(x).max() + 1e-9))
            sf.write(f, x, pipe.sample_rate, subtype="PCM_16")
            print(f.stem, f"{time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    main()
