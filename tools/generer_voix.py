"""Voix de synthèse du jeu (Qwen3-TTS 1.7B, Apache 2.0), enregistrées d'avance : rien ne tourne pendant le jeu.
Chaque voix est inventée par description, jamais copiée d'une personne ; son premier extrait sert ensuite de référence à toutes ses répliques.

assets/generateur_voix/venv/Scripts/python.exe tools/generer_voix.py --essai       un extrait et une réplique par personnage
assets/generateur_voix/venv/Scripts/python.exe tools/generer_voix.py [--ids L1_01,..] [--refaire]
Sorties : assets/voix/references/<personnage>.wav, assets/voix/<identifiant>.wav. Ne pas lancer pendant une session Unreal (carte graphique).

Histoires (docs/HISTOIRES.md) : chaque réplique est jouée directement par VoiceDesign (description du personnage et jeu de la réplique),
même graine par personnage ; chaque prise est mesurée (hauteur médiane selon le sexe, durée selon le texte, empreinte vocale du modèle Base)
et les prises hors norme sont refaites avec d'autres graines.
assets/generateur_voix/venv/Scripts/python.exe tools/generer_voix.py --histoires [<id> ...] [--refaire] [--liste]
Sorties : unreal/VieuxCarre/Data/histoires/<id>/voix/<réplique>.wav et prises.json."""
import argparse
import hashlib
import json
import os
import re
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
    os.environ.setdefault("HF_HUB_OFFLINE", "1")          # tout est déjà là : jamais de téléchargement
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


# ---------------------------------------------------------------- histoires
HISTOIRES = RACINE / "unreal/VieuxCarre/Data/histoires"
JEU_EMOTION = {"neutre": "Natural, spontaneous delivery.", "amuse": "Amused, smiling voice, a little laugh.", "chaleureux": "Warm and tender.",
               "bougon": "Grumpy, curt, muttering.", "mefiant": "Suspicious, guarded, slow.", "trouble": "Troubled, hesitant, unsteady breathing.",
               "emu": "Deeply moved, voice trembling, close to tears.", "agace": "Annoyed, sharp, fast.", "triste": "Very sad, slow, low and broken.",
               "presse": "Urgent, rushed, out of breath."}


def accorde(t, homme):
    t = t.replace("{nom}", "Rémy" if homme else "Camille")
    return re.sub(r"\{([^{}|]*)\|([^{}|]*)\}", lambda m: m[2] if homme else m[1], t)


def repliques(dossier):
    """Toutes les répliques dites d'une histoire : (fichier sans extension, qui, texte, indication de jeu)."""
    h = json.loads((dossier / "histoire.json").read_text(encoding="utf-8"))
    sortie = {}

    def ajoute(ident, qui, texte_f, texte_h, jeu):
        if not re.search(r"\w", texte_f):
            return
        f, m = accorde(texte_f, False), accorde(texte_h, True)
        sortie[ident] = (qui, f, jeu)
        if m != f:
            sortie[ident + "_h"] = (qui, m, jeu)

    def jeu_de(x):
        return x.get("jeu_tts") or " ".join(filter(None, [JEU_EMOTION.get(x.get("emotion", ""), ""), x.get("jeu", "")])) or JEU_EMOTION["neutre"]

    def dite(qui, texte, nom, x):
        cle = f"{qui}|{texte}"
        ajoute(nom or "d_" + hashlib.md5(cle.encode("utf-8")).hexdigest()[:10], qui, texte, texte, jeu_de(x))

    def parcours(x):
        if isinstance(x, list):
            for y in x:
                parcours(y)
            return
        if not isinstance(x, dict):
            return
        if isinstance(x.get("dit"), str) and "garde" not in x and "i" not in x:      # une action
            dite(x.get("qui") or "narrateur", x["dit"], x.get("voix"), x)
        if "ronde" in x:                                                               # un garde
            q = x.get("qui", "")
            for p in x.get("pauses", []):
                if p.get("dit"):
                    dite(q, p["dit"], p.get("voix"), p)
                parcours(p.get("actions", []))
            for cle in ("doute", "pris"):
                if x.get(cle):
                    dite(q, x[cle], x.get(cle + "_voix"), {"jeu_tts": x.get(cle + "_jeu_tts")})
            return
        if "garde" in x and x.get("dit"):                                              # une diversion
            dite(x["garde"], x["dit"], x.get("voix"), x)
        for y in x.values():
            parcours(y)

    parcours(h.get("etapes", {}))
    for nom, d in h.get("dialogues", {}).items():
        for n, x in d["noeuds"].items():
            for i, l in enumerate(x.get("lignes", []), 1):
                ajoute(l.get("id") or f"{nom}_{n}_{i}", l["qui"], l["texte"], l.get("texte_h") or l["texte"], jeu_de(l))
    voix = {a: (v.get("voix_en"), v.get("graine", 1)) for a, v in h.get("acteurs", {}).items()}
    off = h.get("voix_off", {})
    voix["narrateur"] = (off.get("voix_en"), off.get("graine", 1))
    # le personnage joué n'a de voix que si l'histoire la décrit (« voix_joueur ») : Jack Royal, pas Camille ni Rémy
    jr = h.get("voix_joueur", {})
    voix["joueur"] = voix["camille"] = (jr.get("voix_en"), jr.get("graine", 1))
    return sortie, voix


NORMES = {"M": (70.0, 145.0), "F": (160.0, 270.0)}       # hauteur médiane attendue (Hz)


def hauteur(chemin):
    """(fréquence fondamentale médiane des passages voisés, en Hz, par autocorrélation ; durée en secondes)."""
    import numpy as np
    import soundfile as sf
    w, sr = sf.read(chemin)
    n, pas = int(0.04 * sr), int(0.01 * sr)
    mini, maxi = int(sr / 350), int(sr / 55)
    seuil = 0.25 * np.sqrt(np.mean(w ** 2))
    f0 = []
    for i in range(0, len(w) - n, pas):
        x = w[i:i + n] - w[i:i + n].mean()
        if np.sqrt(np.mean(x ** 2)) < seuil:
            continue
        s = np.fft.rfft(x, 2 * n)
        a = np.fft.irfft(s * np.conj(s))[:n]
        a = a / np.maximum(np.arange(n, 0, -1), 1)
        if a[0] <= 0:
            continue
        sommet = a[mini:maxi].max()
        if sommet < 0.45 * a[0]:
            continue
        for k in range(mini + 1, maxi - 1):                 # premier pic proche du maximum : pas l'octave du dessous
            if a[k] >= 0.85 * sommet and a[k] >= a[k - 1] and a[k] >= a[k + 1]:
                f0.append(sr / k)
                break
    return float(np.median(f0)) if f0 else 0.0, len(w) / sr


def histoires(o):
    dossiers = [HISTOIRES / n for n in o.histoires] if o.histoires else sorted(p for p in HISTOIRES.iterdir() if p.is_dir() and not p.name.startswith("_"))
    travaux = []                                                   # (dossier, fichier, qui, description, graine, texte, jeu, empreinte)
    for d in dossiers:
        lignes, voix = repliques(d)
        try:
            prises = json.loads((d / "voix/prises.json").read_text(encoding="utf-8"))
        except Exception:
            prises = {}
        for ident, (qui, texte, jeu) in lignes.items():
            desc, graine = voix.get(qui, (None, 1))
            if not desc:
                print(f"{d.name} : pas de « voix_en » pour {qui}, réplique {ident} ignorée")
                continue
            sha = hashlib.sha1(f"{desc}|{jeu}|{texte}|{graine}".encode("utf-8")).hexdigest()[:12]
            if o.refaire or prises.get(ident, {}).get("sha") != sha or not (d / f"voix/{ident}.wav").exists():
                travaux.append((d, ident, qui, desc, graine, texte, jeu, sha))
        for f in (d / "voix").glob("*.wav"):                        # prises d'un texte disparu
            if f.stem not in lignes and not o.liste:                # --liste ne doit rien effacer
                f.unlink()
        print(f"{d.name} : {len(lignes)} répliques, {sum(t[0] == d for t in travaux)} à générer")
    if o.liste or not travaux:
        return
    import numpy as np
    import soundfile as sf
    import torch
    t0 = time.time()
    infos = {d: json.loads((d / "histoire.json").read_text(encoding="utf-8")) for d in {t[0] for t in travaux}}
    lignes_de = {d: repliques(d)[0] for d in infos}

    def sexe(d, qui):
        if qui == "narrateur":
            return infos[d].get("voix_off", {}).get("sexe", "M")
        if qui in ("joueur", "camille"):
            return infos[d].get("voix_joueur", {}).get("sexe", "M")
        return infos[d].get("acteurs", {}).get(qui, {}).get("sexe", "F")

    def mesure(f, d, qui, texte):
        """(hauteur médiane Hz, durée s, écart à la norme : 0 si la prise est conforme)."""
        h, duree = hauteur(f)
        bas, haut = NORMES[sexe(d, qui)]
        lettres = len(re.sub(r"\W", "", texte))
        ecart = 0.0
        if h and lettres > 6:                                      # un mot seul ne se mesure pas
            ecart += max(0.0, bas - h, h - haut) / bas
        ecart += max(0.0, max(0.35, len(texte) / 26.0) - duree) + max(0.0, duree - (3.5 + len(texte) / 7.0)) / 4.0
        return h, duree, ecart

    def joue(m, t, graine, chemin):
        d, ident, qui, desc, _, texte, jeu, _ = t
        genre = "A MAN. Male voice, low pitched, masculine chest register. " if sexe(d, qui) == "M" else "A WOMAN. Female voice. "
        torch.manual_seed(graine)
        # « langue » de l'histoire : la langue dite (les sous-titres français d'une histoire en anglais sont dans sa table « fr »)
        langue = {"en": "English"}.get(infos[d].get("langue", "fr"), "French")
        w, sr = m.generate_voice_design(text=texte, language=langue, instruct=f"{genre}{desc} {jeu} Film acting, never like a narrator reading.",
                                        max_new_tokens=int(min(2048, 150 + len(texte) * 14)))
        ecrit(chemin, w[0], sr)

    # 1. une première prise par réplique, à la graine du personnage
    #    en_cours.json retient leur empreinte : un travail interrompu reprend sans les rejouer
    faites = {}
    for d in infos:
        try:
            faites[d] = json.loads((d / "voix/en_cours.json").read_text(encoding="utf-8"))
        except Exception:
            faites[d] = {}
    a_jouer = [t for t in travaux if o.refaire or faites[t[0]].get(t[1]) != t[7] or not (t[0] / f"voix/{t[1]}.wav").exists()]
    if a_jouer:
        m = charge("VoiceDesign")
        for t in a_jouer:
            joue(m, t, t[4], t[0] / f"voix/{t[1]}.wav")
            faites[t[0]][t[1]] = t[7]
            (t[0] / "voix/en_cours.json").write_text(json.dumps(faites[t[0]]), encoding="utf-8")
        del m
        torch.cuda.empty_cache()

    # 2. mesures, puis empreintes vocales : la référence d'un personnage est la moyenne de ses prises conformes les plus proches les unes des autres
    def modele_base():
        base = charge("Base")

        def empreinte(f):
            e = base.create_voice_clone_prompt(ref_audio=str(f), x_vector_only_mode=True)[0].ref_spk_embedding.float().cpu().numpy().ravel()
            return e / np.linalg.norm(e)
        return empreinte

    empreinte = modele_base()
    refs, scores, mesures = {}, {}, {}
    for d, qui in sorted({(t[0], t[2]) for t in travaux}, key=str):
        siennes = [(d / f"voix/{i}.wav", v[1]) for i, v in lignes_de[d].items() if v[0] == qui and (d / f"voix/{i}.wav").exists()]
        E = np.stack([empreinte(f) for f, _ in siennes])
        for f, texte in siennes:
            mesures[f] = mesure(f, d, qui, texte)
        bons = [k for k, (f, _) in enumerate(siennes) if mesures[f][2] == 0.0] or list(range(len(siennes)))
        S = E[bons] @ E[bons].T
        noyau = [bons[k] for k in np.argsort(-S.mean(1))[:max(1, (len(bons) + 1) // 2)]]
        r = E[noyau].mean(0)
        refs[(d, qui)] = r / np.linalg.norm(r)
        for (f, _), e in zip(siennes, E):
            scores[f] = float(e @ refs[(d, qui)])

    def fichier(t):
        return t[0] / f"voix/{t[1]}.wav"

    seuils = {(d, q): max(0.55, float(np.median([scores[d / f"voix/{i}.wav"] for i, v in lignes_de[d].items()
                                                 if v[0] == q and (d / f"voix/{i}.wav") in scores])) - 0.08) for d, q in refs}
    ecartees = [t for t in travaux if mesures[fichier(t)][2] > 0.0 or scores[fichier(t)] < seuils[(t[0], t[2])]]
    print(f"{len(ecartees)} prise(s) à refaire sur {len(travaux)}", flush=True)
    graines = {}
    # 3. jusqu'à six autres graines, en deux vagues : d'abord conforme, ensuite la plus proche de la référence
    for vague in (range(1, 4), range(4, 7)):
        ecartees = [t for t in ecartees if mesures[fichier(t)][2] > 0.0 or scores[fichier(t)] < seuils[(t[0], t[2])]]
        if not ecartees:
            break
        del empreinte
        torch.cuda.empty_cache()
        m = charge("VoiceDesign")
        essais = []
        for t in ecartees:
            for k in vague:
                f = t[0] / f"voix/essais/{t[1]}_{k}.wav"
                joue(m, t, t[4] + 1000 * k, f)
                essais.append((t, k, f))
        del m
        torch.cuda.empty_cache()
        empreinte = modele_base()
        for t, k, f in essais:
            bon = fichier(t)
            s = float(empreinte(f) @ refs[(t[0], t[2])])
            mes = mesure(f, t[0], t[2], t[5])
            if (mes[2], -s) < (mesures[bon][2], -scores[bon]):
                bon.write_bytes(f.read_bytes())
                scores[bon], mesures[bon], graines[bon] = s, mes, t[4] + 1000 * k
            f.unlink(missing_ok=True)
    for d in infos:
        try:
            (d / "voix/essais").rmdir()
        except OSError:
            pass

    # voix enregistrée (acteur « filtre » : « bande ») : bande passante étroite, saturation douce, souffle ; après les mesures
    for t in travaux:
        if infos[t[0]].get("acteurs", {}).get(t[2], {}).get("filtre") == "bande":
            f = fichier(t)
            w, sr = sf.read(f, dtype="float32")
            F = np.fft.rfft(w)
            hz = np.fft.rfftfreq(len(w), 1 / sr)
            F *= np.clip((hz - 140) / 160, 0, 1) * np.clip((4600 - hz) / 1200, 0, 1)
            w = np.tanh(np.fft.irfft(F, len(w)) * 1.6) / 1.6
            alea = np.random.default_rng(7)
            w += alea.normal(0, 0.004, len(w)) + 0.002 * np.sin(np.arange(len(w)) * 2 * np.pi * 100 / sr)
            ecrit(f, w, sr)

    # 4. journal des prises et bilan
    for d in infos:
        p = d / "voix/prises.json"
        prises = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        prises = {k: v for k, v in prises.items() if k in lignes_de[d]}
        for t in travaux:
            if t[0] == d:
                f = fichier(t)
                h, duree, ecart = mesures[f]
                prises[t[1]] = {"sha": t[7], "qui": t[2], "similarite": round(scores[f], 3), "hz": round(h), "duree": round(duree, 2),
                                "conforme": ecart == 0.0, "graine": graines.get(f, t[4])}
        p.write_text(json.dumps(prises, ensure_ascii=False, indent=1), encoding="utf-8")
        (d / "voix/en_cours.json").unlink(missing_ok=True)
        for qui in sorted({v["qui"] for v in prises.values()}):
            v = [x for x in prises.values() if x["qui"] == qui]
            s = [x["similarite"] for x in v]
            print(f"{d.name} / {qui} ({sexe(d, qui)}) : {len(v)} prises, {np.median([x['hz'] for x in v]):.0f} Hz (de {min(x['hz'] for x in v)} à {max(x['hz'] for x in v)}), "
                  f"similarité moyenne {sum(s) / len(s):.2f}, la plus faible {min(s):.2f}, hors norme : {sum(not x['conforme'] for x in v)}")
    print(f"terminé en {time.time() - t0:.0f} s, mémoire graphique {torch.cuda.max_memory_allocated() / 2**30:.1f} Go")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--histoires", nargs="*", default=None)
    a.add_argument("--liste", action="store_true")
    a.add_argument("--essai", action="store_true")
    a.add_argument("--ids", default="")
    a.add_argument("--refaire", action="store_true")
    o = a.parse_args()
    if o.histoires is not None:
        return histoires(o)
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
