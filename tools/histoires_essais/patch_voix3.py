exec(open(r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h/patch_voix.py",encoding="utf-8").read().split('P = r"E:/Cities')[0])
g = r"E:/Cities/CityGame/tools/generer_voix.py"
rep(g, """Sorties : assets/voix/references/<personnage>.wav, assets/voix/<identifiant>.wav. Ne pas lancer pendant une session Unreal (carte graphique).\"\"\"""",
"""Sorties : assets/voix/references/<personnage>.wav, assets/voix/<identifiant>.wav. Ne pas lancer pendant une session Unreal (carte graphique).

Histoires (docs/HISTOIRES.md) : chaque réplique est jouée directement par VoiceDesign (description du personnage et jeu de la réplique),
même graine par personnage ; la constance du timbre est mesurée par l'empreinte vocale du modèle Base et les prises écartées sont refaites.
assets/generateur_voix/venv/Scripts/python.exe tools/generer_voix.py --histoires [<id> ...] [--refaire] [--liste]
Sorties : unreal/VieuxCarre/Data/histoires/<id>/voix/<réplique>.wav et prises.json.\"\"\"""")
rep(g, """def main():
    a = argparse.ArgumentParser()""", '''# ---------------------------------------------------------------- histoires
HISTOIRES = RACINE / "unreal/VieuxCarre/Data/histoires"
JEU_EMOTION = {"neutre": "Natural, spontaneous delivery.", "amuse": "Amused, smiling voice, a little laugh.", "chaleureux": "Warm and tender.",
               "bougon": "Grumpy, curt, muttering.", "mefiant": "Suspicious, guarded, slow.", "trouble": "Troubled, hesitant, unsteady breathing.",
               "emu": "Deeply moved, voice trembling, close to tears.", "agace": "Annoyed, sharp, fast.", "triste": "Very sad, slow, low and broken.",
               "presse": "Urgent, rushed, out of breath."}


def accorde(t, homme):
    t = t.replace("{nom}", "Rémy" if homme else "Camille")
    return re.sub(r"\\{([^{}|]*)\\|([^{}|]*)\\}", lambda m: m[2] if homme else m[1], t)


def repliques(dossier):
    """Toutes les répliques dites d'une histoire : (fichier sans extension, qui, texte, indication de jeu)."""
    h = json.loads((dossier / "histoire.json").read_text(encoding="utf-8"))
    sortie = {}

    def ajoute(ident, qui, texte_f, texte_h, jeu):
        if not re.search(r"\\w", texte_f):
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
    return sortie, voix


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
            if f.stem not in lignes:
                f.unlink()
        print(f"{d.name} : {len(lignes)} répliques, {sum(t[0] == d for t in travaux)} à générer")
    if o.liste or not travaux:
        return
    import numpy as np
    import soundfile as sf
    import torch
    t0 = time.time()

    def joue(m, t, graine, chemin):
        d, ident, qui, desc, _, texte, jeu, _ = t
        torch.manual_seed(graine)
        w, sr = m.generate_voice_design(text=texte, language="French", instruct=f"{desc} {jeu} Film acting, never like a narrator reading.",
                                        max_new_tokens=int(min(2048, 150 + len(texte) * 14)))
        ecrit(chemin, w[0], sr)

    # 1. une première prise par réplique, à la graine du personnage
    m = charge("VoiceDesign")
    for t in travaux:
        joue(m, t, t[4], t[0] / f"voix/{t[1]}.wav")
    del m
    torch.cuda.empty_cache()

    # 2. empreintes vocales : la référence d'un personnage est la moyenne des prises les plus proches les unes des autres
    base = charge("Base")

    def empreinte(f):
        e = base.create_voice_clone_prompt(ref_audio=str(f), x_vector_only_mode=True)[0].ref_spk_embedding.float().cpu().numpy().ravel()
        return e / np.linalg.norm(e)

    refs, scores, durees = {}, {}, {}
    for d, qui in sorted({(t[0], t[2]) for t in travaux}, key=str):
        lignes, _ = repliques(d)
        fichiers = [d / f"voix/{i}.wav" for i, v in lignes.items() if v[0] == qui and (d / f"voix/{i}.wav").exists()]
        E = np.stack([empreinte(f) for f in fichiers])
        S = E @ E.T
        noyau = np.argsort(-S.mean(1))[:max(1, (len(E) + 1) // 2)]
        r = E[noyau].mean(0)
        refs[(d, qui)] = r / np.linalg.norm(r)
        for f, e in zip(fichiers, E):
            scores[f] = float(e @ refs[(d, qui)])

    def trop_longue(f, texte):
        return sf.info(f).duration > 4.0 + len(texte) / 7.0

    seuils = {k: max(0.55, float(np.median([s for f, s in scores.items() if f.parent.parent == k[0] and repliques(k[0])[0][f.stem][0] == k[1]])) - 0.08) for k in refs}
    ecartees = [t for t in travaux if scores[t[0] / f"voix/{t[1]}.wav"] < seuils[(t[0], t[2])] or trop_longue(t[0] / f"voix/{t[1]}.wav", t[5])]
    print(f"{len(ecartees)} prise(s) à refaire sur {len(travaux)}", flush=True)
    graines = {}
    if ecartees:
        del base
        torch.cuda.empty_cache()
        m = charge("VoiceDesign")
        essais = []
        for t in ecartees:
            for k in range(1, 5):
                f = t[0] / f"voix/essais/{t[1]}_{k}.wav"
                joue(m, t, t[4] + 1000 * k, f)
                essais.append((t, k, f))
        del m
        torch.cuda.empty_cache()
        base = charge("Base")
        for t, k, f in essais:
            bon = t[0] / f"voix/{t[1]}.wav"
            s = float(empreinte(f) @ refs[(t[0], t[2])])
            if not trop_longue(f, t[5]) and (s > scores[bon] or trop_longue(bon, t[5])):
                bon.write_bytes(f.read_bytes())
                scores[bon], graines[bon] = s, t[4] + 1000 * k
        for t, k, f in essais:
            f.unlink(missing_ok=True)
        for d in {t[0] for t in ecartees}:
            try:
                (d / "voix/essais").rmdir()
            except OSError:
                pass

    # 3. journal des prises et bilan de constance
    for d in {t[0] for t in travaux}:
        p = d / "voix/prises.json"
        prises = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        lignes, _ = repliques(d)
        prises = {k: v for k, v in prises.items() if k in lignes}
        for t in travaux:
            if t[0] == d:
                f = d / f"voix/{t[1]}.wav"
                prises[t[1]] = {"sha": t[7], "qui": t[2], "similarite": round(scores[f], 3), "graine": graines.get(f, t[4]), "duree": round(sf.info(f).duration, 2)}
        p.write_text(json.dumps(prises, ensure_ascii=False, indent=1), encoding="utf-8")
        for qui in sorted({v["qui"] for v in prises.values()}):
            s = [v["similarite"] for v in prises.values() if v["qui"] == qui]
            print(f"{d.name} / {qui} : {len(s)} prises, similarité moyenne {sum(s) / len(s):.2f}, la plus faible {min(s):.2f}")
    print(f"terminé en {time.time() - t0:.0f} s, mémoire graphique {torch.cuda.max_memory_allocated() / 2**30:.1f} Go")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--histoires", nargs="*", default=None)
    a.add_argument("--liste", action="store_true")''')
rep(g, """    o = a.parse_args()
    import torch
    if o.essai:""", """    o = a.parse_args()
    if o.histoires is not None:
        return histoires(o)
    import torch
    if o.essai:""")
rep(g, "import argparse\n", "import argparse\nimport hashlib\nimport json\nimport os\nimport re\n")
rep(g, "def charge(nom):\n    import torch\n", 'def charge(nom):\n    os.environ.setdefault("HF_HUB_OFFLINE", "1")          # tout est déjà là : jamais de téléchargement\n    import torch\n')
print("ok")
