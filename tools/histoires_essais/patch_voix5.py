import io
g = r"E:/Cities/CityGame/tools/generer_voix.py"
t = io.open(g, encoding="utf-8", newline="").read()
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")
a = t.index("    import numpy as np\n    import soundfile as sf\n    import torch\n    t0 = time.time()\n\n    def joue(")
b = t.index("def main():\n    a = argparse.ArgumentParser()")
fin = io.open(r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h/gen_fin.py", encoding="utf-8").read()
t = t[:a] + fin + t[b:]
hauteur = '''NORMES = {"M": (70.0, 145.0), "F": (160.0, 270.0)}       # hauteur médiane attendue (Hz)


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


'''
t = t.replace("def histoires(o):\n", hauteur + "def histoires(o):\n", 1)
t = t.replace("même graine par personnage ; la constance du timbre est mesurée par l'empreinte vocale du modèle Base et les prises écartées sont refaites.",
              "même graine par personnage ; chaque prise est mesurée (hauteur médiane selon le sexe, durée selon le texte, empreinte vocale du modèle Base)\net les prises hors norme sont refaites avec d'autres graines.")
if crlf: t = t.replace("\n", "\r\n")
io.open(g, "w", encoding="utf-8", newline="").write(t)
# données : plus de rires ni de sifflements demandés aux hommes
p = r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h/"
v = io.open(p + "voix_pilote.py", encoding="utf-8").read()
for a_, b_ in [
    ("drawls the ends of sentences, chuckles low in his throat.", "drawls the ends of sentences, male voice, low pitched."),
    ("Very raspy smoker's voice, wheezy chuckle, sly and greasy, nasal, \"\n               \"drawing out words.", "Very raspy smoker's voice, male voice, low pitched, sly and greasy, \"\n               \"drawing out words."),
    ("Light, clear young male voice that climbs \"\n            \"high when he defends himself. Lively film acting.", "Young male voice, low pitched chest voice, \"\n            \"hurried and nervous, never shrill. Lively film acting."),
    ("Comic outrage, offended and amused at once, punching the last words, a chuckle.", "Comic outrage, offended and amused at once, punching the last words, keeping the voice low."),
    ("Gruff affection, teasing, a low laugh.", "Gruff affection, teasing, low and warm."),
    ("Smug bookkeeper: relishing every figure, sing-song, a wheezy chuckle at the end.", "Smug bookkeeper: relishing every figure, slow and low."),
    ("Calling out to a friend across the square: loud, warm, cheerful, drawling.", "Calling out to a friend across the square: firm, warm, drawling, deep chest voice."),
    ("Sudden panic, voice jumping high, shouting while backing away.", "Sudden panic, hurried and tense, backing away, the voice stays in chest register."),
    ("Shouting while running flat out, frightened, breathless.", "Calling back while running, frightened, breathless, deep chest voice."),
    ("Disarmed, stunned, a small shaky voice.", "Disarmed, stunned, low shaky voice."),
]:
    assert a_ in v, a_[:50]
    v = v.replace(a_, b_)
io.open(p + "voix_pilote.py", "w", encoding="utf-8").write(v)
h = io.open(p + "histoire2.py", encoding="utf-8").read()
for a_, b_ in [('"Tired smile, a small breathy laugh, recording himself."', '"Tired smile, low voice, recording himself."'),
               ('"Slow suspicious call, deep."', '"Slow suspicious call, very deep."'),
               ('"genre": "decor", "pieces": [], "nom": "Étienne, sur la bande"', '"genre": "decor", "pieces": [], "sexe": "M", "nom": "Étienne, sur la bande"')]:
    assert a_ in h, a_
    h = h.replace(a_, b_)
io.open(p + "histoire2.py", "w", encoding="utf-8").write(h)
print("ok")
