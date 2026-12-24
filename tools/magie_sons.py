"""Fais-do-do du bayou : un two-step cadien composé et synthétisé ici (accordéon diatonique, violon, triangle, guitare, pied), en boucle.

    python tools/magie_sons.py   ->  assets/sons/magie/magie_cajun.wav
"""
import wave
from pathlib import Path

import numpy as np

SR, D = 48000, Path(__file__).resolve().parent.parent / "assets" / "sons" / "magie"
BPM = 108
T = 60 / BPM                                                   # un temps
rng = np.random.default_rng(12)
NOTE = {n: i for i, n in enumerate("C C# D D# E F F# G G# A A# B".split())}


def hz(n):
    return 440. * 2 ** ((NOTE[n[:-1]] + 12 * (int(n[-1]) - 4) - 9) / 12)


def adsr(n, att=.012, rel=.05, chute=0.):
    e = np.ones(n)
    a, r = min(int(att * SR), n), min(int(rel * SR), n)
    e[:a] *= np.linspace(0, 1, a)
    e[-r:] *= np.linspace(1, 0, r)
    return e * np.exp(-chute * np.arange(n) / SR)


def anche(f, d):
    """Deux anches légèrement désaccordées : le trémolo de l'accordéon."""
    t = np.arange(int(d * SR)) / SR
    x = sum(np.sin(2 * np.pi * f * q * h * t + h) / h ** 1.15 for q in (1., 1.006) for h in range(1, 9) if f * h < 9000)
    return x * adsr(len(t), .02, .045) * (1 + .12 * np.sin(2 * np.pi * 4.6 * t))


def violon(f, d):
    t = np.arange(int(d * SR)) / SR
    ph = 2 * np.pi * f * t + 5. * f / 1000 * np.sin(2 * np.pi * 5.8 * t) * np.minimum(1, t / .25)
    x = sum(np.sin(h * ph) / h * (1.5 if 3 <= h <= 6 else 1.) for h in range(1, 12) if f * h < 10000)
    return x * adsr(len(t), .06, .07)


def corde(f, d):
    t = np.arange(int(d * SR)) / SR
    return sum(np.sin(2 * np.pi * f * h * t) / h * np.exp(-t * (3 + 2.5 * h)) for h in range(1, 7)) * adsr(len(t), .003, .02)


def fer(d, sec):
    t = np.arange(int(d * SR)) / SR
    return sum(a * np.sin(2 * np.pi * f * t) for f, a in ((4210, 1.), (5680, .7), (7340, .5), (9100, .3))) * np.exp(-t * (55 if sec else 9)) * adsr(len(t), .001, .02)


def pied(d=.14):
    t = np.arange(int(d * SR)) / SR
    return (np.sin(2 * np.pi * (80 * t - 120 * t * t)) + .25 * rng.standard_normal(len(t))) * np.exp(-t * 30)


# 16 mesures à deux temps : A A' B A' (sol, ré7, do)
ACC = "G G D D D D G G C C G G D D G G".split() * 2
AIR = [("D5 . B4 D5", "G"), ("G5 . D5 B4", "G"), ("A4 . F#4 A4", "D"), ("C5 B4 A4 .", "D"), ("D5 . D5 E5", "D"), ("F#5 E5 D5 A4", "D"), ("B4 . D5 B4", "G"), ("G4 . . D5", "G"),
       ("E5 . E5 G5", "C"), ("E5 D5 C5 E5", "C"), ("D5 . B4 G4", "G"), ("B4 C5 D5 .", "G"), ("A4 . C5 A4", "D"), ("F#4 A4 D5 C5", "D"), ("B4 . A4 B4", "G"), ("G4 . . .", "G")]
BASSE = {"G": ("G2", "D2"), "D": ("D2", "A2"), "C": ("C2", "G2")}
TRIADE = {"G": ("G3", "B3", "D4"), "D": ("F#3", "A3", "D4"), "C": ("G3", "C4", "E4")}

mes = 2 * T
N = int(len(ACC) * mes * SR)
mix = np.zeros((N, 2))


def pose(x, t0, gain, pan):
    i = int(t0 * SR) % N
    g = gain * np.array([np.sqrt((1 - pan) / 2), np.sqrt((1 + pan) / 2)])
    j = np.arange(i, i + len(x)) % N                          # la queue revient au début : boucle sans couture
    np.add.at(mix, j, x[:, None] * g)


for m, a in enumerate(ACC):
    t0 = m * mes
    reprise = (m // 16) % 2
    for k in range(2):
        pose(corde(hz(BASSE[a][k]), .42), t0 + k * T, .34, -.1)
        pose(pied(), t0 + k * T, .24 if k == 0 else .17, 0)
        for q, n in enumerate(TRIADE[a]):                      # pompe de guitare sur le contretemps
            pose(corde(hz(n), .2), t0 + (k + .5) * T + q * .006, .10, -.45)
    for k in range(8):
        pose(fer(.3, k % 4 != 2), t0 + k * T / 4 + (.012 if k % 2 else 0), .030 if k % 4 == 2 else .018, .5)
    notes = AIR[m % 16][0].split()
    k = 0
    while k < 4:
        n = notes[k]
        d = 1
        while k + d < 4 and notes[k + d] == ".":
            d += 1
        if n != ".":
            f = hz(n)
            t1 = t0 + k * T / 2 + rng.uniform(-.006, .006)
            pose(anche(f, d * T / 2 * .94), t1, .075 if not reprise else .045, -.2)
            if d == 1 and rng.random() < .3:                   # petite note d'agrément
                pose(anche(f * 2 ** (-2 / 12), .05), t1 - .045, .05, -.2)
            if reprise:
                pose(violon(f, d * T / 2 * .97), t1, .085, .3)
        k += d
    for n in TRIADE[a][1:]:                                    # tenue du violon sous l'accordéon
        if not reprise:
            pose(violon(hz(n), mes * .96), t0, .016, .3)

x = mix.copy()
for r, g in ((.043, .20), (.071, .14), (.113, .09)):           # un peu d'air autour
    x += g * np.roll(mix[:, ::-1], int(r * SR), axis=0)
x *= .5 / np.abs(x).max()
D.mkdir(parents=True, exist_ok=True)
with wave.open(str(D / "magie_cajun.wav"), "wb") as w:
    w.setnchannels(2), w.setsampwidth(2), w.setframerate(SR)
    w.writeframes((x * 32767).astype(np.int16).tobytes())
print("magie_cajun", round(N / SR, 1), "s")
