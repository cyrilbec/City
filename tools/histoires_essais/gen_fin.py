    import numpy as np
    import soundfile as sf
    import torch
    t0 = time.time()
    infos = {d: json.loads((d / "histoire.json").read_text(encoding="utf-8")) for d in {t[0] for t in travaux}}
    lignes_de = {d: repliques(d)[0] for d in infos}

    def sexe(d, qui):
        if qui == "narrateur":
            return infos[d].get("voix_off", {}).get("sexe", "M")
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
        w, sr = m.generate_voice_design(text=texte, language="French", instruct=f"{genre}{desc} {jeu} Film acting, never like a narrator reading.",
                                        max_new_tokens=int(min(2048, 150 + len(texte) * 14)))
        ecrit(chemin, w[0], sr)

    # 1. une première prise par réplique, à la graine du personnage
    m = charge("VoiceDesign")
    for t in travaux:
        joue(m, t, t[4], t[0] / f"voix/{t[1]}.wav")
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
        for qui in sorted({v["qui"] for v in prises.values()}):
            v = [x for x in prises.values() if x["qui"] == qui]
            s = [x["similarite"] for x in v]
            print(f"{d.name} / {qui} ({sexe(d, qui)}) : {len(v)} prises, {np.median([x['hz'] for x in v]):.0f} Hz (de {min(x['hz'] for x in v)} à {max(x['hz'] for x in v)}), "
                  f"similarité moyenne {sum(s) / len(s):.2f}, la plus faible {min(s):.2f}, hors norme : {sum(not x['conforme'] for x in v)}")
    print(f"terminé en {time.time() - t0:.0f} s, mémoire graphique {torch.cuda.max_memory_allocated() / 2**30:.1f} Go")


