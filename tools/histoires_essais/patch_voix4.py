exec(open(r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h/patch_voix.py",encoding="utf-8").read().split('P = r"E:/Cities')[0])
g = r"E:/Cities/CityGame/tools/generer_voix.py"
rep(g, """    # 3. journal des prises et bilan de constance
""", """    # voix enregistrée (acteur « filtre » : « bande ») : bande passante étroite, saturation douce, souffle ; après la mesure
    for t in travaux:
        acteurs = json.loads((t[0] / "histoire.json").read_text(encoding="utf-8")).get("acteurs", {})
        if acteurs.get(t[2], {}).get("filtre") == "bande":
            f = t[0] / f"voix/{t[1]}.wav"
            w, sr = sf.read(f, dtype="float32")
            F = np.fft.rfft(w)
            hz = np.fft.rfftfreq(len(w), 1 / sr)
            F *= np.clip((hz - 140) / 160, 0, 1) * np.clip((4600 - hz) / 1200, 0, 1)
            w = np.tanh(np.fft.irfft(F, len(w)) * 1.6) / 1.6
            alea = np.random.default_rng(7)
            w += alea.normal(0, 0.004, len(w)) + 0.002 * np.sin(np.arange(len(w)) * 2 * np.pi * 100 / sr)
            ecrit(f, w, sr)

    # 3. journal des prises et bilan de constance
""")
print("ok")
