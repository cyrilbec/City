"""Voix de synthèse du jeu (Qwen3-TTS 1.7B, Apache 2.0), enregistrées d'avance : rien ne tourne pendant le jeu.
Chaque voix est inventée par description, jamais copiée d'une personne ; son premier extrait sert ensuite de référence à toutes ses répliques.

assets/generateur_voix/venv/Scripts/python.exe tools/generer_voix.py --essai       un extrait et une réplique par personnage
assets/generateur_voix/venv/Scripts/python.exe tools/generer_voix.py [--ids L1_01,..] [--refaire]
Sorties : assets/voix/references/<personnage>.wav, assets/voix/<identifiant>.wav. Ne pas lancer pendant une session Unreal (carte graphique)."""
import argparse
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
MODELES = RACINE / "assets/generateur_voix/modeles"
VOIX = RACINE / "assets/voix"
sys.path.insert(0, str(RACINE / "tools"))

# description de la voix (en anglais, mieux suivie), extrait de référence, graine
PERSONNAGES = {
    "camille": ("A French woman of thirty-three, native Parisian-neutral French accent. Warm, clear mezzo voice, natural and restrained, slightly husky at the end of sentences. "
                "Film acting, intimate, never like an announcer.",
                "Je répare des vitraux. On regarde la lumière, et puis un jour on regarde le plomb. C'est là que les gens cachent des choses.", 11),
    "lucien": ("A seventy-four year old man, old carriage driver, native French speaker with a light Cajun Louisiana lilt. Gravelly, sing-song, warm, a smile in the voice, unhurried. Film acting.",
               "Praline et moi, ça fait dix-neuf ans qu'on fait le tour de cette place. Elle connaît le chemin. Moi, je connais les histoires.", 12),
    "hippolyte": ("A seventy year old man, church sexton, native French speaker. Deep, worn, dry voice, slow pace, short gruff sentences, hidden sadness. Film acting.",
                  "Je ferme à six heures. Pas à six heures cinq. Il y a trente ans que je ferme, et la porte n'a jamais discuté.", 13),
    "wendell": ("A thirty-four year old man, New Orleans trumpet player, speaking fluent French with a soft southern warmth. Bright, playful, rhythmic baritone, breathy laugh. Film acting.",
                "Ma grand-mère disait : si tu ne sais pas quoi dire, joue. Alors moi, je joue tous les soirs.", 14),
    "peintre": ("A sixty year old street painter, native French speaker. Drawling, ironic, slightly nasal voice, deadpan humour. Film acting.",
                "Je peins cette cathédrale depuis quarante ans. Elle ne s'est jamais plainte. Les touristes, si.", 15)}
ESSAI = {"camille": ("essai_camille", "Il me manque depuis trente ans. J'ai le droit de savoir."), "lucien": ("essai_lucien", "Mademoiselle… Il n'y a pas eu de cloche."),
         "hippolyte": ("essai_hippolyte", "Il a laissé quelque chose. Dans le plomb. Je n'ai jamais osé regarder."), "wendell": ("essai_wendell", "Avant dix heures du matin ? Oui, cher.")}


def charge(nom):
    import torch
    from qwen_tts import Qwen3TTSModel
    return Qwen3TTSModel.from_pretrained(str(MODELES / nom), device_map="cuda:0", dtype=torch.bfloat16, attn_implementation="sdpa")


def ecrit(chemin, onde, sr):
    import numpy as np
    import soundfile as sf
    chemin.parent.mkdir(parents=True, exist_ok=True)
    onde = np.asarray(onde, dtype=np.float32).squeeze()
    crete = float(np.abs(onde).max()) if onde.size else 0.0
    if crete < 0.01:
        raise RuntimeError(f"{chemin.name} : son vide")
    sf.write(chemin, onde * min(0.89 / crete, 4.0), sr, subtype="PCM_16")
    print(f"{chemin.name} : {onde.size / sr:.1f} s", flush=True)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--essai", action="store_true")
    a.add_argument("--ids", default="")
    a.add_argument("--refaire", action="store_true")
    o = a.parse_args()
    import torch
    if o.essai:
        lignes = [(i, q, t) for q, (i, t) in ESSAI.items()]
    else:
        import ecrit_recit
        voulus = set(filter(None, o.ids.split(",")))
        lignes = [(r["id"], r["qui"], r["texte"]) for r in ecrit_recit.controle()[1].values() if r["qui"] in PERSONNAGES and (not voulus or r["id"] in voulus)]
    lignes = [x for x in lignes if o.refaire or not (VOIX / f"{x[0]}.wav").exists()]
    manque = [q for q in dict.fromkeys(q for _, q, _ in lignes) if not (VOIX / "references" / f"{q}.wav").exists()]
    t0 = time.time()
    if manque:
        m = charge("VoiceDesign")
        for q in manque:
            desc, texte, graine = PERSONNAGES[q]
            torch.manual_seed(graine)
            w, sr = m.generate_voice_design(text=texte, language="French", instruct=desc)
            ecrit(VOIX / "references" / f"{q}.wav", w[0], sr)
        del m
        torch.cuda.empty_cache()
    if lignes:
        m = charge("Base")
        refs = {}
        for i, q, t in lignes:
            if q not in refs:
                refs[q] = m.create_voice_clone_prompt(ref_audio=str(VOIX / "references" / f"{q}.wav"), ref_text=PERSONNAGES[q][1])
            torch.manual_seed(PERSONNAGES[q][2])
            w, sr = m.generate_voice_clone(text=t, language="French", voice_clone_prompt=refs[q])
            ecrit(VOIX / f"{i}.wav", w[0], sr)
    print(f"terminé en {time.time() - t0:.0f} s, mémoire graphique {torch.cuda.max_memory_allocated() / 2**30:.1f} Go")


if __name__ == "__main__":
    main()
