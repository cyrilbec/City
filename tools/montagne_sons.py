"""Sons de la montagne, synthétisés (boucles sans couture) : chute, torrent, roue du moulin, feu, vent. Sortie : out/montagne/ue/sons/mt_*.wav."""
import wave
from pathlib import Path

import numpy as np

SR = 44100
D = Path(__file__).resolve().parents[1] / "out" / "montagne" / "ue" / "sons"


def bruit(rng, n, bas, haut, pente=0.0):
    """Bruit filtré par bandes (FFT, donc périodique) ; pente : exposant de 1/f."""
    f = np.fft.rfftfreq(n, 1 / SR)
    s = np.fft.rfft(rng.standard_normal(n))
    g = 1 / (1 + (bas / np.maximum(f, 1)) ** 4) / (1 + (f / haut) ** 4) / np.maximum(f, 30) ** pente
    x = np.fft.irfft(s * g, n)
    return x / np.abs(x).std()


def lent(rng, n, f):
    """Enveloppe aléatoire lente et périodique, de moyenne 0 et d'écart 1."""
    k = max(2, int(n / SR * f))
    v = rng.standard_normal(k)
    return np.interp(np.arange(n) * k / n, np.arange(k + 1), np.append(v, v[0]))


def ecrit(nom, x, crete=0.8):
    x = x / np.abs(x).max() * crete
    D.mkdir(parents=True, exist_ok=True)
    with wave.open(str(D / f"{nom}.wav"), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def pose(x, i, y):
    idx = (i + np.arange(len(y))) % len(x)
    x[idx] += y


def bulle(rng, f0, duree, monte=1.6):
    t = np.arange(int(duree * SR)) / SR
    f = f0 * (1 + (monte - 1) * t / duree)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / duree * 5) * np.minimum(t * 800, 1)


rng = np.random.default_rng(3)
n = SR * 12
x = bruit(rng, n, 40, 900, 0.5) + 0.7 * bruit(rng, n, 500, 7000, 0.15) * (1 + 0.12 * lent(rng, n, 6)) + 0.35 * bruit(rng, n, 30, 160, 0.3) * (1 + 0.3 * lent(rng, n, 2))
ecrit("mt_chute", x)

x = 0.55 * bruit(rng, n, 250, 3500, 0.35) * (1 + 0.25 * lent(rng, n, 5)) + 0.25 * bruit(rng, n, 80, 500, 0.5)
for _ in range(1100):
    pose(x, int(rng.integers(n)), bulle(rng, rng.uniform(250, 1400), rng.uniform(0.02, 0.09)) * rng.uniform(0.15, 1.1))
ecrit("mt_torrent", x, 0.7)

n = SR * 18          # la roue fait un tour en 9 s, 22 pales
x = 0.25 * bruit(rng, n, 200, 2500, 0.4)
for k in range(44):
    i = int(k * n / 44 + rng.integers(-800, 800))
    m = int(SR * 0.45)
    t = np.arange(m) / SR
    pose(x, i, bruit(rng, m, 300, 4500, 0.2) * np.minimum(t * 25, 1) * np.exp(-t * 7) * rng.uniform(0.5, 1.0))
    for _ in range(8):
        pose(x, i + int(rng.integers(SR // 3)), bulle(rng, rng.uniform(300, 900), 0.06) * 0.5)
for k in range(8):          # le grincement de l'arbre
    m = int(SR * rng.uniform(0.5, 1.0))
    t = np.arange(m) / SR
    f = rng.uniform(95, 140) * (1 + 0.25 * np.sin(2 * np.pi * t / (m / SR) * 0.5)) + 6 * lent(rng, m, 25)
    ph = np.cumsum(f) / SR
    y = ((ph % 1) - 0.5) * np.sin(np.pi * t / (m / SR)) ** 2 * (1 + 0.6 * lent(rng, m, 40))
    y = np.convolve(y, np.ones(12) / 12, "same")
    pose(x, int(k * n / 8 + rng.integers(SR)), y * 0.9)
ecrit("mt_roue", x, 0.7)

n = SR * 12
x = 0.12 * bruit(rng, n, 60, 600, 0.7) * (1 + 0.4 * lent(rng, n, 7))
for _ in range(260):
    m = int(SR * rng.uniform(0.002, 0.012))
    t = np.arange(m) / SR
    pose(x, int(rng.integers(n)), bruit(rng, max(m, 64), 900, 9000)[:m] * np.exp(-t * 600) * rng.pareto(2.2) * 0.35)
ecrit("mt_feu", x, 0.85)

n = SR * 30
x = bruit(rng, n, 60, 450, 0.6) * np.clip(1 + 0.55 * lent(rng, n, 0.25), 0.2, None) + 0.3 * bruit(rng, n, 900, 5000, 0.3) * np.clip(0.4 + 0.5 * lent(rng, n, 0.18), 0, None)
ecrit("mt_vent", x, 0.5)
print("sons écrits dans", D)
