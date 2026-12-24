"""Sons doux des rencontres (docs/UNREAL.md, « Rencontres »), synthétisés ici (aucun téléchargement) -> unreal/VieuxCarre/Data/rencontres/*.wav."""
import wave
from pathlib import Path

import numpy as np

SR = 32000
SORTIE = Path(__file__).resolve().parents[1] / "unreal/VieuxCarre/Data/rencontres"
R = np.random.default_rng(1704)


def temps(d):
    return np.arange(int(d * SR)) / SR


def bande(x, f0, f1):
    """Passe-bande par transformée de Fourier, à pentes douces (le signal est traité comme un cercle : les boucles restent sans raccord)."""
    s = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    s *= 1 / (1 + (f0 / np.maximum(f, 1.0)) ** 4) / (1 + (f / f1) ** 4)
    return np.fft.irfft(s, len(x))


def bruit(d, f0, f1):
    return bande(R.standard_normal(int(d * SR)), f0, f1)


def ecrit(nom, x, crete):
    x = x / max(1e-9, np.abs(x).max()) * crete
    SORTIE.mkdir(parents=True, exist_ok=True)
    with wave.open(str(SORTIE / f"{nom}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    print(nom, f"{len(x) / SR:.1f} s")


def ronron():
    d = 4.0
    t = temps(d)
    # 25 battements par seconde, plus forts à l'inspiration ; période entière pour boucler
    souffle = 0.65 + 0.35 * np.sin(2 * np.pi * t / 2.0)
    pulses = np.clip(np.sin(2 * np.pi * 25 * t), 0, 1) ** 3
    x = bruit(d, 40, 420) * pulses * souffle + 0.12 * np.sin(2 * np.pi * 50 * t) * pulses * souffle
    ecrit("ronron", x, 0.45)


def halete():
    d = 3.0
    t = temps(d)
    env = np.abs(np.sin(2 * np.pi * 2.0 * t)) ** 2.5 * np.where(np.sin(2 * np.pi * 2.0 * t) > 0, 1.0, 0.6)
    ecrit("halete", bruit(d, 350, 2400) * env * (0.75 + 0.25 * np.sin(2 * np.pi * t / d)), 0.28)


def canne():
    d = 0.7
    t = temps(d)
    env = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 3
    x = bruit(d, 500, 1500) * (1 - t / d) + bruit(d, 1500, 3800) * (t / d)
    ecrit("canne", x * env, 0.35)


def moulinet():
    d = 2.2
    x = np.zeros(int(d * SR))
    t0 = 0.0
    while t0 < d - 0.05:
        i = int(t0 * SR)
        clic = bruit(0.012, 1200, 3500) * np.exp(-temps(0.012) / 0.002)
        x[i:i + len(clic)] += clic * R.uniform(0.6, 1.0)
        t0 += 0.055 + 0.03 * t0
    ecrit("moulinet", x, 0.3)


def note(f, d, att=0.01, tau=0.6, partiels=((1, 1.0), (2.76, 0.25), (5.4, 0.08))):
    t = temps(d)
    x = sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t / (tau / k ** 0.5)) for k, a in partiels if f * k < 9000)
    return x * np.clip(t / att, 0, 1)


def lucioles():
    d = 4.0
    x = np.zeros(int(d * SR))
    for i, f in enumerate((1174.7, 1396.9, 1760.0, 2093.0, 1568.0, 2349.3)):
        n = note(f, 1.8, 0.04, 0.7, ((1, 1.0), (2.0, 0.12)))
        a = int((0.15 + 0.38 * i + R.uniform(0, 0.1)) * SR)
        x[a:a + len(n)] += n[:len(x) - a] * (0.9 - 0.07 * i)
    ecrit("lucioles", bande(x, 300, 5000), 0.22)


def tasse():
    x = note(2350, 0.7, 0.002, 0.18) + 0.5 * np.roll(note(2790, 0.7, 0.002, 0.1), int(0.045 * SR))
    ecrit("tasse", bande(x, 500, 6000), 0.3)


def croque():
    d = 0.55
    x = np.zeros(int(d * SR))
    for _ in range(38):
        a = int(R.uniform(0.0, 0.3) * SR)
        g = bruit(0.016, 700, 3200) * np.exp(-temps(0.016) / 0.003)
        x[a:a + len(g)] += g * R.uniform(0.2, 1.0) * np.exp(-a / SR / 0.14)
    ecrit("croque", x, 0.32)


for f in (ronron, halete, canne, moulinet, lucioles, tasse, croque):
    f()
