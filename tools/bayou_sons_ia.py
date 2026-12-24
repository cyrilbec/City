"""Sons du bayou tirés du générateur local MOSS-SoundEffect v2.0 (voir tools/generer_sons.py) : plusieurs prises par son, triées ensuite par tools/bayou_sons_tri.py.

    assets/generateur_sons/venv/Scripts/python.exe tools/bayou_sons_ia.py [nom,nom...] [--prises 4] [--pas 100]

Se sert de la carte graphique : sous verrou, jamais pendant une session Unreal. Écrit assets/sons/bayou/ia_prises/<nom>_<k>.wav (rien n'est refait)."""
import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEN = ROOT / "assets" / "generateur_sons"
SORTIE = ROOT / "assets" / "sons" / "bayou" / "ia_prises"
FIN = ", soft and calm, distant, natural field recording, high fidelity, no people, no music"
# nom : (durée en s, prises, description)
SONS = {
    # fonds
    "nuit": (30, 5, "Quiet swamp at night, gentle crickets chirping slowly, a few tree frogs far away, still air"),
    "aube": (30, 5, "Peaceful marsh at dawn, sparse songbirds singing far away, gentle morning calm"),
    "jour": (30, 4, "Calm forest wetland on a warm afternoon, a few distant birds, very faint insects, light breeze"),
    "soir": (30, 5, "Swamp at dusk, mellow chorus of frogs croaking softly by the water"),
    "feuillage": (30, 4, "Light breeze gently rustling tree leaves, smooth and quiet"),
    "eau": (30, 4, "Very calm lake water lapping gently against a muddy bank, small ripples"),
    "clapotis": (20, 4, "Small wooden rowboat gliding slowly, water lapping softly against the wooden hull"),
    # cris isolés
    "ouaouaron": (8, 4, "A single bullfrog croaking two deep calls by a quiet pond"),
    "heron": (6, 4, "A single great blue heron giving one hoarse call across the water"),
    "chouette": (10, 4, "A barred owl hooting once in a quiet forest at night"),
    "pic": (6, 4, "A woodpecker drumming on a hollow tree trunk once, far away in a forest"),
    "moqueur": (8, 4, "A mockingbird singing a short gentle phrase in a tree"),
    "tourterelle": (8, 4, "A mourning dove cooing softly in a quiet morning"),
    "cardinal": (8, 4, "A northern cardinal whistling a clear sweet song in a quiet garden"),
    "cigale": (10, 3, "A single cicada far away, its buzz slowly rising and fading"),
    "plouf": (4, 4, "A small fish jumping in still water, one soft splash"),
    "envol": (14, 3, "A large flock of egrets taking off from trees, many soft wing flaps moving away"),
    # pas et barque
    "pas_herbe": (10, 4, "One person walking slowly on soft grass and damp earth, quiet gentle footsteps, close, no birds"),
    "pas_bois": (10, 4, "One person walking slowly on an old wooden dock, soft hollow footsteps on planks, close"),
    "rame": (8, 4, "A single slow paddle stroke in calm water from a wooden boat"),
}
REJET = "human voice, speech, talking, singing, music, melody, hiss, static, white noise, harsh, shrill, loud, distortion, clipping, low quality, synthetic, electronic"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("liste", nargs="?", default="")
    ap.add_argument("--prises", type=int, default=0)
    ap.add_argument("--pas", type=int, default=100)
    o = ap.parse_args()
    noms = o.liste.split(",") if o.liste else list(SONS)
    sys.stdout.reconfigure(encoding="utf-8")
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

    def place(noms):                       # une seule partie du modèle à la fois sur la carte (voir generer_sons.py)
        for n in parties:
            if n not in noms:
                getattr(pipe.engine, n).to("cpu")
        torch.cuda.empty_cache()
        for n in parties:
            if n in noms:
                getattr(pipe.engine, n).to("cuda")
    pipe.engine.load_models_to_device = place
    print(f"modèle chargé en {time.time() - t0:.0f} s", flush=True)
    SORTIE.mkdir(parents=True, exist_ok=True)
    for nom in noms:
        duree, prises, texte = SONS[nom]
        for k in range(o.prises or prises):
            f = SORTIE / f"{nom}_{k}.wav"
            if f.exists():
                continue
            t = time.time()
            x = pipe(prompt=texte + FIN, seconds=duree, seed=2400 + 17 * k, num_inference_steps=o.pas, negative_prompt=REJET, progress_bar_cmd=lambda i: i)
            x = np.nan_to_num(x.float().cpu().numpy().reshape(-1))
            x *= min(1.0, 0.89 / (abs(x).max() + 1e-9))
            sf.write(f, x, pipe.sample_rate, subtype="PCM_16")
            print(f.stem, f"{time.time() - t:.0f} s", flush=True)
    print(f"mémoire graphique au plus : {torch.cuda.max_memory_allocated() / 1e9:.1f} Go")


if __name__ == "__main__":
    main()
