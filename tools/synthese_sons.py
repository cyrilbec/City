"""Sons d'ambiance fabriqués par synthèse (aucun enregistrement) : WAV 48 kHz 16 bits dans assets/sons/synthese/.

    python tools/synthese_sons.py                  tous les sons (environ 2 min)
    python tools/synthese_sons.py fontaine pas_    seulement ceux dont le nom contient un de ces mots
    python tools/synthese_sons.py --controle DOSSIER [--demo]   mesures, spectrogrammes PNG et mélange de démonstration

Tirages à graine fixe (un son = toujours le même fichier). Les boucles sont fabriquées « sur un cercle » : événements qui passent la fin
repris au début, filtres par FFT circulaire : pas de raccord à écouter. Les musiques sont des airs originaux écrits ici, au tempo des
musiciens du jeu (24 temps par clip de 11,667 s, docs/UNREAL.md, « Musiciens (M9) »).
Écrit aussi assets/sons/synthese/index.json ({son: [fichiers]}) que lit tools/sons.py.
"""
import json
import math
import sys
import wave
import zlib
from pathlib import Path

import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parent.parent
SORTIE = ROOT / "assets" / "sons" / "synthese"
SR = 48000
TAU = 2 * math.pi
TEMPS = 11.6666667 / 24          # durée d'un temps des musiciens (123,4 à la noire)


def graine(nom, k=0):
    return np.random.default_rng(zlib.crc32(f"{nom}:{k}".encode()))


def n_(s):
    return int(round(s * SR))


def temps(n):
    return np.arange(n) / SR


def db(v):
    return 10 ** (v / 20)


# ------------------------------------------------------------------ outils
def filtre_fft(x, f_bas=None, f_haut=None, pente=2):
    """Passe-bande sans phase, circulaire (garde les boucles fermées)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.ones_like(f)
    if f_bas:
        g *= (f / f_bas) ** pente / np.sqrt(1 + (f / f_bas) ** (2 * pente))
    if f_haut:
        g /= np.sqrt(1 + (f / f_haut) ** (2 * pente))
    return np.fft.irfft(X * g, len(x))


def bruit(rng, n, couleur=0.0, f_bas=20, f_haut=None):
    """Bruit de spectre en f^-couleur (0 blanc, 0,5 rose, 1 brun), efficace 1, circulaire."""
    f = np.fft.rfftfreq(n, 1 / SR)
    g = np.zeros_like(f)
    g[1:] = f[1:] ** -couleur
    X = g * (rng.standard_normal(len(f)) + 1j * rng.standard_normal(len(f)))
    x = np.fft.irfft(X, n)
    x = filtre_fft(x, f_bas, f_haut)
    return x / (np.std(x) + 1e-12)


def lent(rng, n, f_max, lo=0.0, hi=1.0):
    """Courbe lente aléatoire (périodique) entre lo et hi, variations jusqu'à f_max Hz."""
    k = max(int(n / SR * f_max), 1)
    c = rng.standard_normal(k) + 1j * rng.standard_normal(k)
    X = np.zeros(n // 2 + 1, complex)
    X[1:k + 1] = c
    x = np.fft.irfft(X, n)
    x = (x - x.min()) / (x.max() - x.min() + 1e-12)
    return lo + (hi - lo) * x


def pose(buf, x, i, g=1.0, boucle=True):
    """Ajoute x à partir de l'échantillon i ; en boucle, ce qui dépasse revient au début."""
    n = len(buf)
    if not boucle:
        if i < n:
            m = min(len(x), n - i)
            buf[i:i + m] += g * x[:m]
        return
    i %= n
    while len(x):
        m = min(len(x), n - i)
        buf[i:i + m] += g * x[:m]
        x, i = x[m:], 0


def reverb(x, rng, duree, mouille=0.2, pre=0.01, f_haut=5000, boucle=True):
    """Réverbération : réponse synthétique (bruit qui décroît), convolution circulaire pour une boucle."""
    m = n_(duree)
    ri = rng.standard_normal(m) * np.exp(-6.9 * temps(m) / duree)
    ri = signal.sosfilt(signal.butter(2, f_haut, "low", fs=SR, output="sos"), ri)
    ri = np.concatenate((np.zeros(n_(pre)), ri))
    ri /= np.sqrt(np.sum(ri ** 2))
    if boucle:
        n = len(x)
        r = np.zeros(n)
        pose(r, ri, 0)
        y = np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(r), n)
        return (1 - mouille) * x + mouille * y
    y = signal.fftconvolve(x, ri)
    y[:len(x)] = (1 - mouille) * x + mouille * y[:len(x)]
    y[len(x):] *= mouille
    return y


def env(n, att=0.005, rel=0.02):
    e = np.ones(n)
    a, r = min(n_(att), n), min(n_(rel), n)
    if a:
        e[:a] = .5 - .5 * np.cos(np.pi * np.arange(a) / a)
    if r:
        e[n - r:] *= .5 + .5 * np.cos(np.pi * np.arange(r) / r)
    return e


def decroit(n, tau, att=0.001):
    e = np.exp(-temps(n) / tau)
    a = min(n_(att), n)
    e[:a] *= np.linspace(0, 1, a)
    return e


def bande(x, lo, hi, ordre=2):
    return signal.sosfilt(signal.butter(ordre, [lo, min(hi, SR / 2 - 500)], "band", fs=SR, output="sos"), x)


def passe_bas(x, f, ordre=2):
    return signal.sosfilt(signal.butter(ordre, f, "low", fs=SR, output="sos"), x)


def passe_haut(x, f, ordre=2):
    return signal.sosfilt(signal.butter(ordre, f, "high", fs=SR, output="sos"), x)


def reson(x, f, q):
    b, a = signal.iirpeak(f, q, fs=SR)
    return signal.lfilter(b, a, x)


def partiels(liste, duree, rng, att=0.002):
    """Somme de (fréquence, amplitude, décroissance tau)."""
    n = n_(duree)
    t = temps(n)
    x = np.zeros(n)
    for f, a, tau in liste:
        if f < SR / 2 - 1000:
            x += a * np.exp(-t / tau) * np.sin(TAU * f * t + rng.uniform(0, TAU))
    k = min(n_(att), n)
    x[:k] *= np.linspace(0, 1, k)
    x[-n_(.05):] *= np.linspace(1, 0, n_(.05))
    return x


def stereo(f, nom):
    """Deux canaux indépendants (graines différentes) : fond large."""
    return np.stack([f(graine(nom, 0)), f(graine(nom, 1))], axis=1)


# ------------------------------------------------------------------ voix (brouhaha, jamais de mot)
VOYELLES = [(730, 1090, 2440), (530, 1840, 2480), (390, 1990, 2550), (570, 840, 2410), (440, 1020, 2240), (300, 870, 2240), (660, 1720, 2410), (490, 1350, 1690)]


def une_voix(rng, n, f0, debit=4.5, bavard=.6):
    """Une personne qui parle : syllabes (source à harmoniques + trois formants), consonnes en souffle, phrases et silences."""
    x = np.zeros(n)
    i = int(rng.uniform(0, n))
    fait = 0
    while fait < n:
        phrase = n_(rng.uniform(.8, 3.5))
        silence = int(phrase * (1 - bavard) / bavard * rng.uniform(.4, 1.6))
        j = 0
        pente = rng.uniform(-.18, .05)
        while j < phrase:
            d = n_(rng.uniform(.6, 1.4) / debit)
            t = temps(d)
            f = f0 * (1 + pente * j / phrase) * rng.uniform(.88, 1.18) * (1 + rng.uniform(-.1, .1) * t / t[-1] + .012 * np.sin(TAU * 5.3 * t + rng.uniform(0, 6)))
            ph = TAU * np.cumsum(f) / SR
            src = sum(np.sin(k * ph) / k ** 1.15 for k in range(1, min(int(4000 / f0), 24))) + .12 * rng.standard_normal(d)
            fm = VOYELLES[rng.integers(len(VOYELLES))]
            ech = 1.15 if f0 > 165 else 1.0
            y = sum(g * reson(src, fk * ech * rng.uniform(.93, 1.07), q) for fk, g, q in zip(fm, (1.0, .6, .25), (6, 9, 11)))
            y *= env(d, .03, .06) * rng.uniform(.45, 1.0)
            if rng.random() < .35:
                c = n_(rng.uniform(.02, .07))
                souffle = bande(rng.standard_normal(c), *[(2500, 7000), (1200, 3500), (4000, 9000)][rng.integers(3)]) * env(c, .008, .02) * .18
                pose(x, souffle, i + j - c // 2)
            pose(x, y, i + j)
            j += int(d * rng.uniform(.85, 1.05))
        i += phrase + silence
        fait += phrase + silence
    return x


def brouhaha(rng, n, voix, loin=2500, salle=.7, mouille=.45, rires=0.0, bavard=.55):
    """`voix` personnes à des distances différentes, noyées : aucune ne doit se détacher."""
    x = np.zeros(n)
    for k in range(voix):
        femme = rng.random() < .45
        v = une_voix(rng, n, rng.uniform(175, 255) if femme else rng.uniform(95, 145), rng.uniform(3.8, 5.5), bavard)
        d = rng.uniform(.25, 1.0)                                   # proche -> 1
        v = filtre_fft(v, 140, 900 + loin * d)
        x += v / (np.std(v) + 1e-9) * d ** 1.5
    for k in range(int(rires * n / SR / 60)):                       # éclats de rire collectifs, lointains
        base = int(rng.uniform(0, n))
        f0 = rng.uniform(220, 340)
        pas = rng.uniform(.17, .22)
        for s in range(int(rng.integers(4, 8))):
            d = n_(pas * .65)
            f = f0 * (1 - .04 * s) * (1 - .15 * temps(d) / (d / SR))
            ph = TAU * np.cumsum(f) / SR
            src = sum(np.sin(h * ph) / h for h in range(1, 10)) + .35 * rng.standard_normal(d)
            y = reson(src, 800, 5) + .6 * reson(src, 1500, 8)
            y = filtre_fft(y * env(d, .02, .05), 250, 2600)
            pose(x, y, base + n_(s * pas), 1.6 * math.sqrt(voix) * (1 - .1 * s))
    x = reverb(x, rng, salle, mouille, .02, 3500)
    return x / np.std(x)


# ------------------------------------------------------------------ insectes, vent, eau
def cigales(rng, n, loin=1.0):
    """Cigales d'été : plusieurs mâles, bourdonnement aigu haché (80 à 220 impulsions par seconde) qui enfle puis retombe."""
    x = np.zeros(n)
    t = temps(n)
    for k in range(9):
        fc = rng.uniform(4200, 7800)
        pouls = rng.uniform(90, 210)
        porteuse = bruit(rng, n, 0, fc * .9, fc * 1.1) + .45 * np.sin(TAU * round(fc * n / SR) / (n / SR) * t + 2.5 * lent(rng, n, 25))
        am = (.5 + .5 * np.cos(TAU * round(pouls * n / SR) / (n / SR) * t)) ** 1.5
        enfle = np.clip(lent(rng, n, .12) * 1.8 - .55, 0, 1) ** 1.4
        x += porteuse * (.25 + .75 * am) * (enfle + .04) * rng.uniform(.3, 1.0)
    x = filtre_fft(x, 2800, 9500 * loin)
    return x / np.std(x)


def grillons(rng, n):
    """Nuit : grillons (trains de 3 ou 4 impulsions pures vers 4 à 5 kHz) et quelques sauterelles (grésillement rythmé)."""
    x = np.zeros(n)
    dur = n / SR
    for k in range(14):
        f = rng.uniform(3900, 5200)
        periode = dur / round(dur / rng.uniform(.35, .9))
        nb = int(rng.integers(3, 5))
        d = n_(.016)
        imp = np.sin(TAU * f * temps(d)) * np.abs(np.sin(np.pi * np.arange(d) / d)) ** 2
        chirp = np.zeros(n_(.03 * nb))
        for j in range(nb):
            pose(chirp, imp, n_(.03 * j), 1.0, False)
        g = rng.uniform(.08, 1.0) ** 2
        dec = rng.uniform(0, periode)
        for j in range(int(round(dur / periode))):
            if rng.random() > .04:
                pose(x, chirp, n_(dec + j * periode + rng.normal(0, .006)), g)
    for k in range(3):                                              # sauterelles
        base = bande(rng.standard_normal(n_(.035)), 5500, 9500) * env(n_(.035), .004, .012)
        pas = rng.uniform(.09, .13)
        debut = rng.uniform(0, dur)
        for s in range(3):
            d0 = debut + s * dur / 3 + rng.uniform(-2, 2)
            for j in range(int(rng.integers(8, 30))):
                pose(x, base, n_(d0 + j * pas), .5)
    x += .04 * bruit(rng, n, 0, 3500, 9000)
    x = reverb(x, rng, .4, .2, .02, 9000)
    return x / np.std(x)


def feuillage(rng, n):
    """Vent léger dans les chênes et les palmes : souffle aigu par rafales et petits froissements."""
    g = lent(rng, n, .25, 0, 1) ** 1.6
    x = bruit(rng, n, .2, 700, 6500) * (.25 + g)
    x += .5 * bruit(rng, n, .5, 250, 1400) * (.2 + g ** 2)
    for k in range(int(n / SR * 55)):
        i = int(rng.uniform(0, n))
        if rng.random() < .15 + g[i]:
            d = n_(rng.uniform(.004, .02))
            pose(x, bande(rng.standard_normal(d), 2000, 9000) * env(d, .001, d / SR), i, rng.uniform(.1, .9) * (g[i] + .2))
    return x / np.std(x)


def gouttes(rng, n, par_s, f_lo, f_hi, gain=1.0, tau=(.006, .025)):
    """Bulles d'eau : sinus très brefs dont la hauteur monte."""
    x = np.zeros(n)
    for k in range(int(n / SR * par_s)):
        f = math.exp(rng.uniform(math.log(f_lo), math.log(f_hi)))
        ta = rng.uniform(*tau)
        d = n_(ta * 4)
        t = temps(d)
        y = np.sin(TAU * f * (t + .25 * t * t / (ta * 4))) * decroit(d, ta, .0015)
        pose(x, y, int(rng.uniform(0, n)), gain * rng.uniform(.1, 1.0) ** 2)
    return x


def fontaine(rng, n=None):
    n = n or n_(20)
    jet = bruit(rng, n, .15, 1200, 9000) * (.8 + .2 * lent(rng, n, 6))
    chute = bruit(rng, n, .5, 300, 2500) * (.75 + .25 * lent(rng, n, 9))
    x = .5 * jet + .55 * chute + 1.6 * gouttes(rng, n, 420, 700, 5200) + 1.2 * gouttes(rng, n, 45, 350, 900, tau=(.012, .04))
    return reverb(x, rng, .5, .15)


def berge(rng, n):
    """Fleuve : eau qui bat le quai, vent, grondement lointain."""
    houle = (.5 + .5 * np.sin(TAU * round(n / SR / 4.3) * temps(n) / (n / SR) + 2 * lent(rng, n, .2))) ** 3
    x = .5 * bruit(rng, n, .7, 60, 600) * (.5 + .5 * lent(rng, n, .3))
    x += .55 * bruit(rng, n, .4, 300, 3000) * (.12 + houle)
    x += .7 * gouttes(rng, n, 25, 250, 1500, tau=(.01, .05)) * (.3 + houle)
    x += .18 * bruit(rng, n, .3, 500, 5000) * lent(rng, n, .2) ** 2
    return x / np.std(x)


def vent(rng, n, force=1.0):
    g = lent(rng, n, .3) ** 1.5
    x = bruit(rng, n, .9, 40, 900) * (.35 + g) + .25 * force * bruit(rng, n, .3, 600, 4000) * g ** 2
    return x


def pluie(rng, n, forte):
    x = bruit(rng, n, .25, 500 if not forte else 250, 9000) * (.85 + .15 * lent(rng, n, 2))
    x = x * (.5 if not forte else 1.0) + 2.0 * gouttes(rng, n, 260 if not forte else 900, 900, 6000, tau=(.002, .007))
    if forte:
        x += .7 * bruit(rng, n, .9, 60, 700)
    return x


def tonnerre(rng, k):
    n = n_(9)
    x = np.zeros(n)
    loin = [900, 350, 180][k]
    for j in range(int(rng.integers(6, 11))):
        d = n_(rng.uniform(1.2, 3.5))
        y = bruit(rng, d, 1.0, 25, loin * rng.uniform(.6, 1.6)) * decroit(d, d / SR / 3.5, rng.uniform(.01, .2) + .1 * k)
        pose(x, y, n_(rng.uniform(0, 3.5) * (j > 0)), rng.uniform(.3, 1.0), False)
    return reverb(x, rng, 3.0, .35, .05, 900, False)[:n] * env(n, .01, 2.0)


# ------------------------------------------------------------------ fonds composés
def trafic_lointain(rng, n, passages=True):
    """Circulation à plusieurs rues : grondement grave continu et quelques véhicules qui montent et s'éloignent."""
    x = bruit(rng, n, .9, 35, 500) * (.7 + .3 * lent(rng, n, .2))
    if passages:
        for k in range(int(n / SR / 9) + 1):
            d = n_(rng.uniform(6, 11))
            f0 = rng.uniform(48, 85)
            t = temps(d)
            f = f0 * (1 + .12 * t / t[-1])
            ph = TAU * np.cumsum(f) / SR
            y = .5 * bruit(rng, d, .5, 150, 900) + .25 * sum(np.sin(h * ph) / h for h in (2, 3, 4))
            pose(x, y * np.abs(np.sin(np.pi * t / t[-1])) ** 2.5, int(rng.uniform(0, n)), rng.uniform(.4, .9))
    return x / np.std(x)


def oiseaux_chanteurs(rng, n, par_min=10):
    """Moineaux et étourneaux dans les arbres : petits sifflements descendants, par deux ou trois."""
    x = np.zeros(n)
    for k in range(int(n / SR / 60 * par_min)):
        base = int(rng.uniform(0, n))
        f = rng.uniform(3200, 5200)
        g = rng.uniform(.15, .8)
        for j in range(int(rng.integers(1, 5))):
            d = n_(rng.uniform(.045, .09))
            t = temps(d)
            fi = f * (1 + rng.uniform(-.25, .15) * t / t[-1] + .06 * np.sin(TAU * rng.uniform(25, 45) * t))
            ph = TAU * np.cumsum(fi) / SR
            pose(x, (np.sin(ph) + .2 * np.sin(2 * ph)) * np.abs(np.sin(np.pi * t / t[-1])) ** 1.5, base + n_(j * .11), g)
    return reverb(x, rng, .9, .3, .03, 7000)


def tintement(rng, verre=True):
    """Verre, assiette ou couvert : partiels inharmoniques brefs."""
    if verre:
        f = rng.uniform(1900, 3600)
        p = [(f, 1, .22), (f * 2.32, .45, .12), (f * 3.86, .2, .07), (f * 1.006, .5, .2)]
        d = .7
    else:
        f = rng.uniform(900, 2200)
        p = [(f, 1, .05), (f * 1.73, .7, .04), (f * 2.9, .5, .03), (f * 4.4, .3, .02)]
        d = .25
    x = partiels(p, d, rng, .0008)
    c = n_(.004)
    x[:c] += .5 * bande(rng.standard_normal(c), 2000, 9000) * env(c, .0005, .003)
    return x


def vaisselle(rng, n, par_min=40):
    x = np.zeros(n)
    for k in range(int(n / SR / 60 * par_min)):
        base = int(rng.uniform(0, n))
        verre = rng.random() < .5
        g = rng.uniform(.1, 1.0) ** 1.5
        for j in range(int(rng.integers(1, 4))):
            pose(x, tintement(rng, verre), base + n_(j * rng.uniform(.04, .2)), g * rng.uniform(.5, 1))
    return reverb(x, rng, .6, .25, .01, 8000)


def mix(*couches):
    """(signal d'efficace quelconque, niveau en dB par rapport à une référence) -> somme des couches ramenées à efficace 1."""
    return sum(x / (np.sqrt(np.mean(x ** 2)) + 1e-12) * db(g) for x, g in couches)


def fond_place(rng, nuit):
    n = n_(48)
    c = [(brouhaha(rng, n, 22 if nuit else 14, 2600, 1.1, .5, rires=5 if nuit else 1.5, bavard=.65 if nuit else .5), 0),
         (trafic_lointain(rng, n), -5)]
    if not nuit:
        c.append((oiseaux_chanteurs(rng, n, 14), -12))
    return mix(*c)


def fond_rues(rng, k):
    n = n_(45)
    t = temps(n)
    hum = sum(np.sin(TAU * round(f * 45) / 45 * t + rng.uniform(0, 6)) * a for f, a in ((60, .4), (120, 1), (180, .5), (240, .25), (360, .12)))
    clim = mix((hum, -8), (bruit(rng, n, .5, 150, 3000), 0))
    return mix((trafic_lointain(rng, n), 0), (clim, -7 + 2 * k), (brouhaha(rng, n, 5, 1500, 1.0, .6, bavard=.35), -9 - 3 * k), (vaisselle(rng, n, 8 + 8 * k), -18))


def fond_bourbon(rng):
    """La nuit rue Bourbon : foule dense, rires, musique des bars derrière leurs murs, verres."""
    n = n_(96 * TEMPS)                                              # tombe sur la mesure de la musique
    m = sum(morceau("jazz_bar", inst, n) for inst in ("trompette", "guitare", "contrebasse", "caisse", "grosse_caisse"))
    m = np.roll(m, int(rng.integers(n)))                            # un autre bar : décalé d'un canal à l'autre par la graine
    bar = filtre_fft(m, 70, 650) + .25 * filtre_fft(m, 650, 2200)
    bar2 = np.roll(filtre_fft(m, 55, 320), n // 3 + 1234)
    bar = reverb(bar + .5 * bar2, rng, .8, .3)
    return mix((brouhaha(rng, n, 30, 2600, .9, .4, rires=9, bavard=.7), 0), (bar, -4), (vaisselle(rng, n, 30), -17), (trafic_lointain(rng, n, False), -12))


def fond_nef(rng):
    """Nef : air très calme, grave, et quelques petits bruits que la voûte prolonge (bois d'un banc, pas lointain)."""
    n = n_(40)
    x = np.zeros(n)
    for k in range(9):
        i = int(rng.uniform(0, n))
        if k % 3:
            d = n_(.09)
            y = (reson(rng.standard_normal(d), rng.uniform(180, 420), 6) + .3 * bande(rng.standard_normal(d), 800, 2500)) * decroit(d, .018)
            pose(x, y, i, rng.uniform(.4, 1.0))
        else:                                                       # trois ou quatre pas
            for j in range(int(rng.integers(3, 5))):
                pose(x, pas(rng, "marbre"), i + n_(j * .62), .25 * (1 - .12 * j))
    x = reverb(x, rng, 4.5, .85, .05, 3000)
    return mix((bruit(rng, n, 1.1, 30, 500), 0), (x, -6), (brouhaha(rng, n, 3, 900, 3.0, .8, bavard=.2), -14))


def fond_cours(rng):
    n = n_(30)
    return mix((fontaine(rng, n), -8), (feuillage(rng, n), -4), (trafic_lointain(rng, n, False), -6))


# ------------------------------------------------------------------ cloches, fleuve
def cloche(rng, f, duree=8.0, mince=True):
    """Cloche : partiels inharmoniques (bourdon, fondamental, tierce mineure, quinte, nominal...), doublets qui battent, longue résonance."""
    T = duree / 3.2
    rapports = [(.5, .25 if mince else .7, 1.0), (1.0, .7, .7), (1.19, .65, .55), (1.5, .35, .4), (2.0, 1.0, .45), (2.51, .4, .28), (2.66, .3, .25),
                (3.01, .45, .22), (4.07, .28, .14), (5.33, .2, .09), (6.7, .12, .06)]
    p = []
    for r, a, tau in rapports:
        p += [(f * r, a, tau * T), (f * r + rng.uniform(.4, 1.6), a * .45, tau * T * .9)]
    x = partiels(p, duree, rng, .003)
    c = n_(.03)
    x[:c] += 1.2 * bande(rng.standard_normal(c), f * 2, f * 9) * decroit(c, .006)
    return x


def carillon(rng, suite, pas_s, duree_note, fin=7.0):
    x = np.zeros(n_(pas_s * len(suite) + fin))
    for i, f in enumerate(suite):
        if f:
            pose(x, cloche(rng, f, duree_note), n_(i * pas_s), rng.uniform(.85, 1.0), False)
    x = reverb(x, rng, 1.8, .22, .09, 4500, False)
    return x[:n_(pas_s * len(suite) + fin)] * env(n_(pas_s * len(suite) + fin), .002, 1.5)


def corne(rng, k):
    """Corne de bateau : accord grave et cuivré, attaque molle, écho sur l'eau."""
    d = [3.5, 2.2, 4.5][k]
    n = n_(d)
    t = temps(n)
    base = [110.0, 146.8, 87.3][k]
    x = np.zeros(n)
    for f, g in [(base, 1), (base * 1.26, .7), (base * 1.5, .5)]:
        ph = TAU * np.cumsum(f * (1 - .03 * np.exp(-t / .15) + .002 * np.sin(TAU * 4 * t))) / SR
        x += g * sum(np.sin(h * ph) / h ** 1.1 * np.exp(-((h * f - 450) / 900) ** 2) for h in range(1, 20))
    x *= env(n, .18, .5)
    x = passe_bas(np.concatenate((x, np.zeros(n_(.1)))), 1400)
    return reverb(x, rng, 3.5, .35, .25, 1500, False)


def mouette(rng, k):
    x = np.zeros(n_(2.2))
    i = 0
    for j in range([3, 5, 2][k]):
        d = n_(rng.uniform(.16, .34))
        t = temps(d)
        u = t / t[-1]
        f = rng.uniform(1100, 1400) * (1 + .5 * np.sin(np.pi * u ** .6) - .15 * u + .02 * np.sin(TAU * 33 * t))
        ph = TAU * np.cumsum(f) / SR
        y = sum(a * np.sin(h * ph) for h, a in ((1, .5), (2, 1), (3, .6), (4, .25))) * np.abs(np.sin(np.pi * u)) ** .7
        y += .2 * bande(rng.standard_normal(d), 2000, 4500) * np.sin(np.pi * u)
        pose(x, y, i, 1 - .1 * j, False)
        i += d + n_(rng.uniform(.04, .12))
    return reverb(passe_bas(x, 6000), rng, 1.4, .25, .05, 5000, False)


# ------------------------------------------------------------------ rue
def sabot(rng):
    """Fer sur bitume : « clop » creux et bref."""
    d = n_(.12)
    y = partiels([(rng.uniform(750, 950), 1, .012), (rng.uniform(1500, 1900), .6, .008), (rng.uniform(2600, 3200), .35, .005), (rng.uniform(180, 240), .7, .018)], .12, rng, .0007)
    y[:d] += bande(rng.standard_normal(d), 900, 5000) * decroit(d, .006) * .8
    return y


def caleche_pas(rng):
    """Mule au pas, quatre battues par foulée de 150 cm à 2,2 m/s (la vitesse des calèches du jeu) ; grelots légers au rythme de la tête."""
    foulee = 150 / 220
    nf = 12
    n = n_(foulee * nf)
    x = np.zeros(n)
    fers = [sabot(rng) for _ in range(8)]
    for f in range(nf):
        for j, g in enumerate((1.0, .75, .92, .7)):
            t = (f + j / 4 + (.02 if j % 2 else 0)) * foulee + rng.normal(0, .008)
            pose(x, fers[(2 * f + j) % 8], n_(t), g * rng.uniform(.8, 1.05))
        for h in range(2):                                          # grelots
            base = n_((f + h / 2 + .08) * foulee)
            for k in range(int(rng.integers(5, 10))):
                fr = rng.uniform(3000, 6500)
                y = partiels([(fr, 1, .03), (fr * 1.47, .5, .02)], .12, rng, .001)
                pose(x, y, base + n_(rng.uniform(0, .07)), .035 * rng.uniform(.4, 1))
    return reverb(x, rng, .7, .18, .015, 6000)


def caleche_roues(rng):
    n = n_(8)
    x = .7 * bruit(rng, n, .8, 60, 700) * (.6 + .4 * lent(rng, n, 9)) + .12 * bruit(rng, n, .3, 900, 4000) * lent(rng, n, 14) ** 3
    for k in range(34):                                             # cahots : bois et ferrures
        d = n_(.07)
        y = (reson(rng.standard_normal(d), rng.uniform(150, 650), 5) * 2.5 + .3 * bande(rng.standard_normal(d), 1500, 4500)) * decroit(d, .012)
        pose(x, y, int(rng.uniform(0, n)), rng.uniform(.2, .8))
    for k in range(5):                                              # grincement discret
        d = n_(rng.uniform(.15, .3))
        t = temps(d)
        ph = TAU * np.cumsum(rng.uniform(380, 560) * (1 + .08 * np.sin(np.pi * t / t[-1]))) / SR
        pose(x, sum(np.sin(h * ph) / h for h in (1, 2, 3, 5)) * np.abs(np.sin(np.pi * t / t[-1])) ** 2, int(rng.uniform(0, n)), .06)
    return x


def ebrouement(rng, k):
    """Naseaux qui vibrent : souffle grave haché à 20-30 Hz."""
    n = n_(rng.uniform(.7, 1.1))
    t = temps(n)
    f = np.linspace(rng.uniform(24, 32), rng.uniform(14, 19), n)
    am = (.5 + .5 * np.cos(TAU * np.cumsum(f) / SR)) ** 3
    x = (bande(rng.standard_normal(n), 120, 1600) + .25 * bande(rng.standard_normal(n), 1600, 5000)) * (.1 + am)
    x *= env(n, .03, .4) * np.exp(-t / .7)
    return reverb(x, rng, .4, .15, .01, 4000, False)


def moteur(rng):
    """Moteur au ralenti / petite vitesse (la vitesse de lecture monte avec la voiture)."""
    n = n_(6)
    t = temps(n)
    f0 = round(34 * 6) / 6                                          # allumages par seconde
    ph = TAU * f0 * t + .25 * lent(rng, n, 7, -1, 1)
    x = sum(a * np.sin(h * ph + rng.uniform(0, 6)) for h, a in ((1, 1), (2, .8), (3, .45), (4, .35), (5, .2), (6, .15), (8, .1)))
    x += .9 * bruit(rng, n, .6, 80, 900) * (.55 + .45 * np.cos(ph))
    x += .12 * bruit(rng, n, 0, 1500, 6000)
    return filtre_fft(x, 30, 2500)


def roulement(rng):
    n = n_(6)
    return mix((bruit(rng, n, .5, 250, 3000), 0), (bruit(rng, n, .9, 50, 300), -3)) * (.9 + .1 * lent(rng, n, 5))


def circulation_source(rng, k):
    return trafic_lointain(rng, n_(24), True)


def sirene(rng, k):
    n = n_(14)
    t = temps(n)
    per = [4.5, 3.2][k]
    f = 650 + 500 * (.5 - .5 * np.cos(TAU * t / per)) ** 1.2
    ph = TAU * np.cumsum(f) / SR
    x = np.sin(ph) + .35 * np.sin(2 * ph) + .2 * np.sin(3 * ph)
    x = passe_bas(x, 1500) * np.abs(np.sin(np.pi * t / t[-1])) ** 1.5
    return reverb(x, rng, 2.5, .55, .2, 1500, False)


def tramway(rng):
    x = np.zeros(n_(3))
    for i, t0 in enumerate((0, .38)):
        y = partiels([(620, 1, .5), (1488, .6, .3), (2170, .35, .2), (3020, .2, .12), (623, .5, .5)], 2.4, rng)
        pose(x, y, n_(t0), 1 - .2 * i, False)
    return reverb(x, rng, 1.5, .2, .05, 5000, False)


def climatiseur(rng, k):
    n = n_(8)
    t = temps(n)
    f = [59.875, 50.0, 60.0][k] * 2
    hum = sum(a * np.sin(TAU * round(f * h * 4) / 8 * t + rng.uniform(0, 6)) for h, a in ((1, 1), (2, .45), (3, .3), (4, .12)))
    pales = round([23, 17, 29][k] * 8) / 8
    souffle = bruit(rng, n, .5, 120, [2500, 1800, 4000][k]) * (.85 + .15 * np.sin(TAU * pales * t))
    return mix((souffle, 0), (hum, -6), (bruit(rng, n, 0, 2000, 7000), -22))


def goutte_clim(rng, k):
    d = n_(.18)
    t = temps(d)
    y = np.sin(TAU * [900, 1300][k] * (t + 3 * t * t)) * decroit(d, .018, .001) + .4 * bande(rng.standard_normal(d), 2000, 6000) * decroit(d, .004)
    return reverb(y, rng, .35, .2, .01, 6000, False)


def neon(rng):
    n = n_(4)
    t = temps(n)
    x = sum(a * np.sin(TAU * h * 60 * t + rng.uniform(0, 6)) for h, a in ((2, 1), (4, .5), (6, .4), (8, .3), (10, .2), (16, .12)))
    x += .5 * bruit(rng, n, 0, 3000, 8000) * np.abs(np.sin(TAU * 60 * t)) ** 6
    return x * (.9 + .1 * lent(rng, n, 4))


def drapeau(rng, k):
    n = n_(6)
    g = lent(rng, n, .8)
    x = .25 * bruit(rng, n, .6, 100, 1500) * (.3 + g)
    for j in range(int(rng.integers(14, 22))):                      # claquements de toile
        i = int(rng.uniform(0, n))
        d = n_(rng.uniform(.03, .08))
        y = bande(rng.standard_normal(d), 250, 2500) * decroit(d, .014, .002)
        pose(x, y, i, 1.5 * g[i] + .2)
    return x


def roucoulement(rng, k):
    """Pigeon : « rou-crouou » grave (300 à 550 Hz) roulé."""
    motif = [(.28, .0, 1.0), (.5, .08, .9), (.22, .06, .7)] if k % 2 == 0 else [(.18, 0, .7), (.62, .05, 1.0)]
    x = np.zeros(n_(1.9))
    i = n_(.02)
    f0 = rng.uniform(330, 440)
    for d_, trou, g in motif:
        d = n_(d_ * rng.uniform(.85, 1.15))
        i += n_(trou)
        t = temps(d)
        u = t / t[-1]
        f = f0 * (1 + .22 * np.sin(np.pi * u) - .08 * u)
        ph = TAU * np.cumsum(f) / SR
        roule = .55 + .45 * np.sin(TAU * rng.uniform(22, 28) * t) if d_ > .4 else 1
        y = (np.sin(ph) + .18 * np.sin(2 * ph) + .06 * np.sin(3 * ph)) * roule * np.abs(np.sin(np.pi * u)) ** .8
        y += .04 * bande(rng.standard_normal(d), 300, 1200) * np.sin(np.pi * u)
        pose(x, y, i, g, False)
        i += d
    return reverb(x, rng, .5, .18, .01, 3000, False)


def envol(rng, k):
    """Battements d'ailes : claquements de souffle qui s'accélèrent puis s'éloignent."""
    x = np.zeros(n_(2.6))
    for oiseau in range(int(rng.integers(3, 8))):
        t = rng.uniform(0, .5)
        pas_ = rng.uniform(.085, .12)
        g = rng.uniform(.4, 1.0)
        for j in range(int(rng.integers(9, 18))):
            d = n_(.055)
            y = bande(rng.standard_normal(d), 300, 3500 * (1 - .03 * j)) * env(d, .006, .035)
            y[:n_(.008)] += bande(rng.standard_normal(n_(.008)), 1500, 6000) * .7 * env(n_(.008), .001, .006)
            pose(x, y, n_(t), g * math.exp(-j / 9), False)
            t += pas_ * (.85 + .02 * j)
    return reverb(x, rng, .6, .15, .01, 5000, False)


def applaudissements(rng, k):
    n = n_([4.5, 3.5][k])
    x = np.zeros(n + n_(.1))
    for m in range([14, 8][k]):                                     # personnes
        f = rng.uniform(900, 2200)
        per = rng.uniform(.24, .38)
        t = rng.uniform(0, .5)
        fin = rng.uniform(.6, 1.0) * n / SR
        g = rng.uniform(.3, 1.0)
        while t < fin:
            d = n_(.025)
            y = (reson(rng.standard_normal(d), f * rng.uniform(.9, 1.1), 2) + .2 * rng.standard_normal(d)) * decroit(d, .004, .0006)
            pose(x, y, n_(t), g * (1 - .6 * t / fin), False)
            t += per * rng.uniform(.92, 1.08)
    return reverb(x, rng, .7, .25, .02, 7000, False)


def terrasse(rng, k):
    n = n_(22 + 4 * k)
    return mix((brouhaha(rng, n, 4 + k, 3500, .5, .3, rires=2.5, bavard=.5), 0), (vaisselle(rng, n, 45), -9))


def groupe(rng, k):
    n = n_(18 + 3 * k)
    return brouhaha(rng, n, 2 + k % 2, 3000, .35, .2, rires=2.0, bavard=.42)


def ventilateur(rng):
    n = n_(6)
    t = temps(n)
    pale = round(7.5 * 6) / 6
    return mix((bruit(rng, n, .8, 60, 1400) * (.6 + .4 * (.5 + .5 * np.cos(TAU * pale * t)) ** 2), 0), (np.sin(TAU * 120 * t) + .4 * np.sin(TAU * 240 * t), -20),
               (bruit(rng, n, 0, 3000, 6000), -28))


def carnet(rng, k):
    n = n_(.7)
    x = np.zeros(n)
    if k < 2:                                                       # page tournée
        t = temps(n)
        x = bande(rng.standard_normal(n), 1200, 9000) * np.abs(np.sin(np.pi * t / t[-1])) ** 2 * (.3 + lent(rng, n, 30))
    else:                                                           # crayon
        for j in range(4):
            d = n_(rng.uniform(.06, .13))
            pose(x, bande(rng.standard_normal(d), 2500, 7500) * env(d, .02, .03) * (.4 + .6 * lent(rng, d, 60)), n_(.03 + j * .16), 1, False)
    return x


def trousseau(rng, k):
    x = np.zeros(n_(1.0))
    for j in range(14):
        f = rng.uniform(2200, 6000)
        pose(x, partiels([(f, 1, .06), (f * 1.62, .7, .04), (f * 2.7, .3, .02)], .3, rng, .0005), n_(rng.uniform(0, .5) if j % 3 else rng.uniform(0, .1)), rng.uniform(.2, 1), False)
    return x


# ------------------------------------------------------------------ pas de Camille (sandales plates, femme de 60 kg)
def pas(rng, sol, k=0):
    n = n_(.42)
    x = np.zeros(n)

    def choc(i, lo, hi, tau, g, att=.0012):
        d = n_(min(tau * 7, .25))
        pose(x, bande(rng.standard_normal(d), lo, hi) * decroit(d, tau, att), i, g, False)

    def grains(i, duree, nb, lo, hi, g):
        for _ in range(nb):
            d = n_(rng.uniform(.0015, .006))
            f = rng.uniform(lo, hi)
            pose(x, bande(rng.standard_normal(d), f * .7, f * 1.4) * decroit(d, d / SR / 3, .0003), i + n_(rng.beta(1.6, 3) * duree), g * rng.uniform(.2, 1.0) ** 1.5, False)

    pointe = n_(rng.uniform(.07, .11))                              # talon puis avant du pied
    for i, g in ((n_(.004), 1.0), (pointe, rng.uniform(.4, .65))):
        if sol in ("brique", "dalle", "marbre", "bitume"):
            f = {"brique": (110, 700), "dalle": (130, 900), "marbre": (160, 1100), "bitume": (90, 550)}[sol]
            choc(i, *f, {"brique": .010, "dalle": .012, "marbre": .013, "bitume": .012}[sol], g)
            choc(i, 1200, {"brique": 5000, "dalle": 6500, "marbre": 9000, "bitume": 3800}[sol], .0035, g * {"brique": .35, "dalle": .45, "marbre": .6, "bitume": .22}[sol], .0004)
            grains(i, .05, {"brique": 14, "dalle": 7, "marbre": 0, "bitume": 18}[sol], 2500, 8000, .07 * g)
        elif sol == "gravillon":
            choc(i, 90, 600, .014, .6 * g, .006)
            grains(i, .13, int(80 * g), 1500, 7500, .55)
        elif sol == "bois":
            y = partiels([(rng.uniform(95, 130), 1, .045), (rng.uniform(190, 250), .7, .03), (rng.uniform(380, 520), .4, .018)], .3, rng, .002)
            pose(x, y, i, .28 * g, False)
            choc(i, 150, 2200, .009, .8 * g)
        elif sol == "herbe":
            choc(i, 70, 500, .02, .5 * g, .008)
            grains(i, .15, int(45 * g), 2500, 8000, .12)
        elif sol == "mouille":
            choc(i, 150, 1800, .022, g, .004)
            choc(i + n_(.012), 1500, 7000, .03, .3 * g, .01)
            grains(i + n_(.02), .12, 16, 1200, 5000, .25 * g)
    frott = n_(.09)                                                 # semelle qui quitte le sol
    pose(x, bande(rng.standard_normal(frott), 900, 4500) * env(frott, .04, .045), pointe - n_(.04), {"marbre": .015, "bois": .02}.get(sol, .04), False)
    s = {"marbre": .9, "bois": .25}.get(sol)
    if s:
        x = reverb(x, rng, s, .16 if sol == "marbre" else .08, .012, 7000, False)[:n]
    return x * env(len(x), .0005, .05)


# ------------------------------------------------------------------ musique (airs originaux, écrits pour le jeu)
# Blues en 12 mesures (si bémol pour la fanfare, fa pour les solistes) ; une mesure = 4 temps des musiciens. Hauteurs en demi-tons MIDI.
GRILLE = [0, 5, 0, 0, 5, 5, 0, 0, 7, 5, 0, 7]
# mélodie par mesure : (temps dans la mesure, durée en temps, degré en demi-tons au-dessus de la tonique)
MELODIE = [
    [(0, .66, 7), (.66, .34, 9), (1, 1, 12), (2.66, .34, 9), (3, 1, 7)],
    [(0, 1.66, 9), (1.66, .34, 5), (2, 1, 9), (3, 1, 10)],
    [(0, .66, 12), (.66, .34, 9), (1, .66, 7), (1.66, .34, 4), (2, 2, 7)],
    [(.66, .34, 4), (1, 1, 7), (2, .66, 10), (2.66, 1.34, 12)],
    [(0, 1, 9), (1.66, .34, 9), (2, .66, 12), (2.66, .34, 9), (3, 1, 5)],
    [(0, .66, 9), (.66, .34, 10), (1, 2, 12), (3.66, .34, 9)],
    [(0, 1, 7), (1, .66, 4), (1.66, .34, 7), (2, 1, 12), (3, 1, 9)],
    [(0, 3, 7), (3.66, .34, 9)],
    [(0, .66, 11), (.66, .34, 14), (1, 1, 11), (2, .66, 7), (2.66, 1.34, 11)],
    [(0, 1, 10), (1, .66, 9), (1.66, .34, 5), (2, 2, 9)],
    [(0, .66, 7), (.66, .34, 4), (1, .66, 0), (1.66, .34, 4), (2, 1, 7), (3, .66, 9), (3.66, .34, 7)],
    [(0, 1.66, 12), (2.66, .34, 7), (3, .66, 9), (3.66, .34, 11)],
]
REPONSE = [   # second chorus : plus haut, plus syncopé
    [(0, 1.5, 12), (1.66, .34, 12), (2, .66, 15), (2.66, 1.34, 12)],
    [(.66, .34, 12), (1, 1, 14), (2, .66, 12), (2.66, .34, 9), (3, 1, 5)],
    [(0, .66, 4), (.66, .34, 7), (1, .66, 9), (1.66, .34, 7), (2, 2, 12)],
    [(0, .66, 16), (.66, .34, 14), (1, 1, 12), (2.66, 1.34, 10)],
    [(0, 2.5, 9), (2.66, .34, 12), (3, 1, 14)],
    [(0, .66, 17), (.66, .34, 14), (1, 1, 12), (2, 1.5, 9)],
    [(0, 1, 12), (1.66, .34, 9), (2, .66, 7), (2.66, .34, 4), (3, 1, 7)],
    [(0, 2, 12), (2.66, .34, 4), (3, .66, 7), (3.66, .34, 9)],
    [(0, 1, 14), (1, 1, 11), (2, .66, 14), (2.66, 1.34, 19)],
    [(0, .66, 17), (.66, .34, 14), (1, 2, 12), (3, 1, 9)],
    [(0, .66, 12), (.66, .34, 9), (1, .66, 7), (1.66, .34, 4), (2, .66, 0), (2.66, .34, 4), (3, 1, 7)],
    [(0, 1, 12), (1, 1, 7), (2, 2, 12)],
]


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def note_cuivre(rng, m, dur, inst, force=1.0):
    """Note d'instrument à vent : harmoniques dont la brillance suit l'attaque, vibrato tardif, souffle, formants du pavillon."""
    n = n_(dur + .06)
    t = temps(n)
    f = hz(m)
    vib = {"trompette": .006, "saxophone": .009, "trombone": .005, "souba": .002}[inst] * np.clip((t - .18) / .25, 0, 1)
    chute = 1 - .025 * np.exp(-t / (.045 if inst == "trombone" else .02))
    if inst == "trombone":                                          # coulisse : on arrive sur la note par en dessous
        chute = 1 - .07 * np.exp(-t / .06)
    ph = TAU * np.cumsum(f * chute * (1 + vib * np.sin(TAU * 5.4 * t + rng.uniform(0, 6)))) / SR
    att = {"trompette": .028, "saxophone": .045, "trombone": .06, "souba": .05}[inst]
    e = env(n, att, .07) * (.85 + .15 * np.exp(-t / .2))
    centre, larg = {"trompette": (1300, 1900), "saxophone": (700, 1300), "trombone": (600, 900), "souba": (230, 320)}[inst]
    x = np.zeros(n)
    brill = e ** 1.6 * force
    for h in range(1, int(min(7000 / f, 28)) + 1):
        a = math.exp(-((h * f - centre) / larg) ** 2) + .35 / h
        if inst == "saxophone" and h % 2 == 0:
            a *= .65
        x += a * brill ** (min(h, 12) * .12) * np.sin(h * ph + .3 * h)
    souffle = bande(rng.standard_normal(n), max(f * 2, 300), 5000)
    x = x * e + souffle * e * (.11 if inst == "saxophone" else .035) + souffle * np.exp(-t / .015) * .2
    return x * force


def note_corde(rng, m, dur, tau=1.0, brillance=.5):
    """Corde pincée (Karplus-Strong)."""
    n = n_(dur)
    N = int(round(SR / hz(m)))
    exc = passe_bas(rng.standard_normal(N), 800 + 6000 * brillance, 1)
    exc -= exc.mean()
    g = math.exp(-N / SR / tau)
    a = np.zeros(N + 2)
    a[0] = 1
    a[N] = -g * .5
    a[N + 1] = -g * .5
    imp = np.zeros(n)
    imp[:N] = exc[:min(N, n)]
    y = signal.lfilter([1], a, imp)
    return y * env(n, .001, .03)


def batterie(rng, quoi):
    if quoi == "caisse":
        d = n_(.16)
        return bande(rng.standard_normal(d), 900, 7000) * decroit(d, .035) + partiels([(190, .7, .04), (330, .4, .025)], .16, rng, .001)
    if quoi == "grosse":
        d = n_(.4)
        t = temps(d)
        return np.sin(TAU * np.cumsum(62 + 45 * np.exp(-t / .03)) / SR) * decroit(d, .11, .003) + .3 * bande(rng.standard_normal(d), 60, 900) * decroit(d, .012)
    d = n_(.6)                                                      # cymbale
    y = bande(rng.standard_normal(d), 4000, 12000) * decroit(d, .1, .001)
    return y + .25 * partiels([(f, 1, .15) for f in (3150, 4420, 5870, 7010, 8530)], .6, rng)


def morceau(air, inst, n=None):
    """Piste d'un instrument, exactement en boucle. `air` : fanfare_a (si bémol, 2 chorus), fanfare_b (fa), solo_a, solo_b, jazz_bar."""
    rng = graine(f"{air}:{inst}")
    ton, chorus = {"fanfare_a": (58, (MELODIE, REPONSE)), "fanfare_b": (53, (REPONSE, MELODIE)), "solo_a": (58, (MELODIE, REPONSE)),
                   "solo_b": (53, (REPONSE, MELODIE)), "jazz_bar": (55, (REPONSE, MELODIE))}[air]
    longueur = n_(96 * TEMPS)
    x = np.zeros(longueur)

    def joue(y, temps_, g=1.0, flou=.008):
        pose(x, y, n_(temps_ * TEMPS + rng.normal(0, flou)), g * rng.uniform(.85, 1.08))

    for c, melodie in enumerate(chorus):
        for mes in range(12):
            b0 = c * 48 + mes * 4
            acc = GRILLE[mes]
            tierce = 4
            if inst in ("trompette", "saxophone_solo"):
                for t_, d_, deg in melodie[mes]:
                    m = ton + deg + (0 if inst == "trompette" else 0)
                    while m > 79:
                        m -= 12
                    joue(note_cuivre(rng, m, d_ * TEMPS * .9, "trompette" if inst == "trompette" else "saxophone", 1.0 if t_ % 1 == 0 else .85), b0 + t_)
            elif inst == "saxophone":                               # contrechant : notes tenues sur la tierce et la septième
                for t_, d_, deg in ((0, 1.8, acc + tierce), (2, 1.0, acc + 7), (3.66, .34, acc + 9 if mes % 2 else acc + 10)):
                    m = ton + deg
                    while m > 70:
                        m -= 12
                    joue(note_cuivre(rng, m, d_ * TEMPS * .92, "saxophone", .8), b0 + t_)
            elif inst == "trombone":                                # glissés et réponses dans les trous de la trompette
                motif = [(1, .9, acc + 7), (3, .9, acc + 4)] if mes % 2 == 0 else [(.66, .34, acc + 2), (1, .9, acc + 4), (3, .66, acc + 0), (3.66, .34, acc - 1)]
                for t_, d_, deg in motif:
                    m = ton - 12 + deg
                    joue(note_cuivre(rng, m, d_ * TEMPS * .92, "trombone", .85), b0 + t_)
            elif inst in ("souba", "contrebasse"):
                base = ton - 24 + acc
                while base < 34:
                    base += 12
                suite = ((0, 0), (1, 4 if mes % 4 == 3 else 7), (2, 7), (3, 9)) if inst == "contrebasse" else ((0, 0), (2, 7 if base < 42 else -5))
                if inst == "souba" and mes % 4 == 3:
                    suite = ((0, 0), (1, 4), (2, 7), (3, 9))
                for t_, deg in suite:
                    if inst == "souba":
                        joue(note_cuivre(rng, base + deg, TEMPS * .65, "souba"), b0 + t_, flou=.006)
                    else:
                        joue(note_corde(rng, base + deg, TEMPS * .95, .5, .15), b0 + t_)
            elif inst == "guitare":                                 # basse sur 1 et 3, accords septièmes sur 2 et 4 (contretemps balancé)
                r = ton - 12 + acc
                for t_ in (0, 2):
                    joue(note_corde(rng, r - 12 + (0 if t_ == 0 else 7), 2 * TEMPS, .9, .3), b0 + t_, .9)
                for t_ in (1, 3, 3.66):
                    for j, deg in enumerate((4, 10, 12, 16)):
                        if t_ == 3.66 and mes % 2 == 0:
                            break
                        joue(note_corde(rng, r + deg, TEMPS * (.55 if t_ != 3.66 else .3), .22, .55), b0 + t_ + j * .02, .35 if t_ != 3.66 else .22, .003)
            elif inst == "caisse":                                  # seconde ligne : roulements et accents syncopés
                for t_, g in ((0, .35), (.66, .25), (1, 1.0), (1.66, .3), (2, .3), (2.66, .7), (3, 1.0), (3.33, .3), (3.66, .5)):
                    joue(batterie(rng, "caisse"), b0 + t_, g * .8, .004)
                if mes % 4 == 3:
                    for j in range(10):
                        joue(batterie(rng, "caisse"), b0 + 2.6 + j * .14, .25 + .04 * j, .002)
            elif inst == "grosse_caisse":
                for t_, g in ((0, 1.0), (2, .8)) + (((3.66, .9),) if mes % 2 else ((1.66, .45),)):
                    joue(batterie(rng, "grosse"), b0 + t_, g, .004)
                for t_ in (1, 3):
                    joue(batterie(rng, "cymbale"), b0 + t_, .28, .004)
    if n and n != longueur:
        x = np.resize(np.concatenate((x, x)), n)
    return x


def piste(air, inst):
    """Piste finie : timbre adouci (entendu à quelques mètres, dehors) et un peu de rue autour."""
    x = morceau(air, inst)
    haut = {"caisse": 8000, "grosse_caisse": 7000, "guitare": 4500, "souba": 1800}.get(inst, 3800)
    x = filtre_fft(x, 45 if inst in ("souba", "grosse_caisse", "guitare") else 130, haut, 1)
    return reverb(x, graine(air + inst, 9), .8, .16, .018, 3500)


def natchez(rng):
    """Orgue à vapeur, très loin sur le fleuve : sifflets un peu faux, air original court, noyé."""
    air = [(0, 1, 7), (1, 1, 12), (2, .5, 11), (2.5, .5, 12), (3, 1, 16), (4, 2, 14), (6, 1, 11), (7, 1, 7), (8, 1, 9), (9, 1, 14), (10, .5, 12), (10.5, .5, 11),
           (11, 1, 12), (12, 3, 12)]
    pas_ = .42
    x = np.zeros(n_(16 * pas_ * 1 + 4))
    faux = {d: rng.normal(0, .09) for d in range(30)}
    for t_, d_, deg in air:
        n = n_(d_ * pas_ * .92)
        t = temps(n)
        ph = TAU * np.cumsum(hz(67 + deg + faux[deg]) * (1 + .006 * np.sin(TAU * 6 * t) - .012 * np.exp(-t / .05))) / SR
        y = np.sin(ph) + .25 * np.sin(2 * ph) + .2 * np.sin(3 * ph) + .25 * bande(rng.standard_normal(n), 800, 3000)
        pose(x, y * env(n, .03, .06), n_(t_ * pas_), 1, False)
    x = bande(x, 400, 2200) * (.75 + .25 * lent(rng, len(x), 1.2))
    return reverb(x, rng, 2.5, .5, .15, 2000, False)


# ------------------------------------------------------------------ catalogue
# son -> (fabriques des variantes, boucle, stéréo, efficace visé dBFS, plafond de crête dBFS)
def v(f, *args):
    return [lambda rng, a=a: f(rng, a) for a in args]


S = {}


def son(nom, fabriques, boucle, rms, st=False, crete=-1.0):
    S[nom] = (fabriques, boucle, st, rms, crete)


son("fond_place_jour", [lambda r: fond_place(r, False)], True, -26, True)
son("fond_place_nuit", [lambda r: fond_place(r, True)], True, -24, True)
son("fond_insectes_jour", [lambda r: cigales(r, n_(40))], True, -30, True)
son("fond_insectes_nuit", [lambda r: grillons(r, n_(36))], True, -31, True)
son("fond_feuillage", [lambda r: feuillage(r, n_(36))], True, -30, True)
son("fond_nef", [fond_nef], True, -36, True)
son("fond_rues", v(fond_rues, 0, 1), True, -29, True)
son("fond_berge", [lambda r: berge(r, n_(36))], True, -27, True)
son("fond_bourbon_nuit", [fond_bourbon], True, -21, True)
son("fond_cours", [fond_cours], True, -30, True)
son("cloches_quart", [lambda r: carillon(r, [hz(76), hz(80), hz(78), hz(71)], .62, 4.0, 4.0)], False, -20)
son("cloches_heure", [lambda r: carillon(r, [hz(64)], .1, 7.5, 6.5)], False, -20)
son("cloches_angelus", [lambda r: carillon(r, [hz(69), hz(69), hz(69), 0, 0] * 3 + [0, hz(69)] * 9, 1.35, 6.0, 6.0)], False, -22)
son("fontaine", [fontaine], True, -22)
son("pigeons_roucoulement", v(roucoulement, 0, 1, 2, 3, 4), False, -25)
son("pigeons_envol", v(envol, 0, 1, 2, 3), False, -23)
son("mouette", v(mouette, 0, 1, 2), False, -24)
son("caleche_pas", [caleche_pas], True, -24)
son("caleche_roues", [caleche_roues], True, -28)
son("mule_ebrouement", v(ebrouement, 0, 1, 2), False, -26)
son("voiture_moteur", [moteur], True, -26)
son("voiture_roulement", [roulement], True, -26)
son("circulation_lointaine", v(circulation_source, 0, 1), True, -28)
son("sirene_lointaine", v(sirene, 0, 1), False, -28)
son("tramway_cloche", [tramway], False, -24)
son("corne_bateau", v(corne, 0, 1, 2), False, -20)
son("natchez_orgue", [natchez], False, -26)
son("climatiseur", v(climatiseur, 0, 1, 2), True, -27)
son("climatiseur_goutte", v(goutte_clim, 0, 1), False, -28)
son("neon", [neon], True, -32)
son("drapeau_vent", v(drapeau, 0, 1), True, -30)
son("terrasse", v(terrasse, 0, 1), True, -27)
son("discussion_groupe", v(groupe, 0, 1, 2, 3), True, -28)
son("applaudissements", v(applaudissements, 0, 1), False, -23)
son("ventilateur", [ventilateur], True, -34)
son("carnet", v(carnet, 0, 1, 2, 3), False, -30)
son("trousseau", v(trousseau, 0, 1, 2), False, -28)
for _sol, _nb, _rms in (("brique", 10, -27), ("dalle", 8, -27), ("marbre", 8, -28), ("gravillon", 8, -27), ("bois", 8, -26), ("herbe", 8, -32), ("bitume", 8, -30), ("mouille", 8, -27)):
    son("pas_" + _sol, [lambda r, s=_sol: pas(r, s) for _ in range(_nb)], False, _rms)
son("pluie_legere", [lambda r: pluie(r, n_(20), False)], True, -28, True)
son("pluie_forte", [lambda r: pluie(r, n_(20), True)], True, -20, True)
son("tonnerre", v(tonnerre, 0, 1, 2), False, -20)
son("vent", [lambda r: vent(r, n_(24)), lambda r: vent(r, n_(20), 1.6)], True, -28, True)
# musiciens : une piste par instrument (spatialisées chacune sur son musicien), toutes de la même longueur (96 temps)
for _inst in ("trompette", "trombone", "saxophone", "souba", "caisse", "grosse_caisse"):
    son("fanfare_" + _inst, [lambda r, i=_inst, a=a: piste(a, i) for a in ("fanfare_a", "fanfare_b")], True,
        {"trompette": -22, "trombone": -24, "saxophone": -25, "souba": -23, "caisse": -25, "grosse_caisse": -24}[_inst])
son("solo_trompette", [lambda r, a=a: piste(a, "trompette") for a in ("solo_a", "solo_b")], True, -23)
son("solo_saxophone", [lambda r, a=a: piste(a, "saxophone_solo") for a in ("solo_a", "solo_b")], True, -23)
son("solo_guitare", [lambda r, a=a: piste(a, "guitare") for a in ("solo_a", "solo_b")], True, -25)


def finit(x, boucle, rms, crete):
    """Sans composante continue, efficace visé, crêtes retenues par une saturation douce ; boucle tournée pour raccorder en un passage calme."""
    x = np.asarray(x, float)
    x = x - x.mean(axis=0)
    if not boucle:
        n = len(x)
        bas = max(n_(.004), 1)
        e = env(n, .0008, min(.03, n / SR / 4))
        x = x * (e if x.ndim == 1 else e[:, None])
        fin = np.abs(x if x.ndim == 1 else x.max(axis=1))
        utile = np.nonzero(fin > fin.max() * 10 ** (-60 / 20))[0]
        if len(utile):
            x = x[:min(utile[-1] + bas, n)]
            x[-bas:] *= np.linspace(1, 0, bas) if x.ndim == 1 else np.linspace(1, 0, bas)[:, None]
    g = db(rms) / (np.sqrt(np.mean(x ** 2)) + 1e-12)
    x = x * g
    plafond = db(crete)
    seuil = plafond * .6
    fort = np.abs(x) > seuil
    x[fort] = np.sign(x[fort]) * (seuil + (plafond - seuil) * np.tanh((np.abs(x[fort]) - seuil) / (plafond - seuil)))
    if boucle:                                                      # la boucle commence là où le saut est le plus petit
        m = x if x.ndim == 1 else x.sum(axis=1)
        saut = np.abs(m - np.roll(m, 1)) + .3 * np.abs(m)
        x = x if "musique" == boucle else np.roll(x, -int(np.argmin(saut)), axis=0)
    return x


def ecrit(chemin, x):
    rng = np.random.default_rng(1)
    y = np.clip(np.round(x * 32767 + rng.random(x.shape) - rng.random(x.shape)), -32768, 32767).astype("<i2")
    with wave.open(str(chemin), "wb") as w:
        w.setnchannels(1 if x.ndim == 1 else 2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(y.tobytes())


def lit(chemin):
    with wave.open(str(chemin), "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768
        return x.reshape(-1, w.getnchannels()) if w.getnchannels() > 1 else x


def fabrique(filtres):
    SORTIE.mkdir(parents=True, exist_ok=True)
    index = {}
    for nom, (fabs, boucle, st, rms, crete) in S.items():
        index[nom] = [f"synthese/{nom}_{k}.wav" for k in range(len(fabs))]
        if filtres and not any(f in nom for f in filtres):
            continue
        for k, f in enumerate(fabs):
            if st:
                x = stereo(f, f"{nom}_{k}")
            else:
                x = f(graine(nom, k))
            mus = nom.startswith(("fanfare_", "solo_"))            # la musique reste calée sur le premier temps
            ecrit(SORTIE / f"{nom}_{k}.wav", finit(x, "musique" if mus else boucle, rms, crete))
        print("[synthese]", nom, len(fabs), flush=True)
    (SORTIE / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")


# ------------------------------------------------------------------ contrôle (mesures, images, démonstration)
def spectrogramme(x, titre, chemin=None, l=900, h=260):
    from PIL import Image, ImageDraw
    m = x if x.ndim == 1 else x.mean(axis=1)
    nf = 2048
    if len(m) < nf * 2:
        m = np.concatenate((m, np.zeros(nf * 2 - len(m))))
    pas_ = max((len(m) - nf) // (l - 1), 1)
    fen = np.hanning(nf)
    S_ = np.array([np.abs(np.fft.rfft(m[i * pas_:i * pas_ + nf] * fen)) if i * pas_ + nf <= len(m) else np.zeros(nf // 2 + 1) for i in range(l)]).T
    S_ = 20 * np.log10(S_ / (nf / 4) + 1e-9)
    f = np.geomspace(40, 16000, h)[::-1]
    img = S_[np.clip((f / SR * nf).astype(int), 0, nf // 2)]
    u = np.clip((img + 90) / 70, 0, 1)
    rgb = np.stack([np.clip(1.6 * u - .2, 0, 1), np.clip(1.8 * u - .75, 0, 1), np.clip(np.sin(u * np.pi) * .7 + (u - .8) * 3, 0, 1)], axis=2)
    im = Image.new("RGB", (l + 50, h + 18), "black")
    im.paste(Image.fromarray((rgb * 255).astype(np.uint8)), (50, 18))
    d = ImageDraw.Draw(im)
    d.text((4, 4), f"{titre}  ({len(x) / SR:.2f} s)", fill="white")
    for fr in (100, 300, 1000, 3000, 10000):
        y = 18 + int((1 - math.log(fr / 40) / math.log(16000 / 40)) * (h - 1))
        d.text((4, y - 5), f"{fr}", fill="white")
        d.line((45, y, 50, y), fill="white")
    if chemin:
        im.save(chemin)
    return im


def mesure(x, boucle):
    m = x if x.ndim == 1 else x.mean(axis=1)
    rms = 20 * math.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)
    crete = 20 * math.log10(np.abs(x).max() + 1e-12)
    X = np.abs(np.fft.rfft(m)) ** 2
    f = np.fft.rfftfreq(len(m), 1 / SR)
    centre = float((f * X).sum() / (X.sum() + 1e-12))
    bandes = [float(X[(f >= a) & (f < b)].sum() / (X.sum() + 1e-12)) for a, b in ((0, 250), (250, 2000), (2000, 6000), (6000, 24000))]
    r = {"duree_s": round(len(x) / SR, 2), "rms_db": round(rms, 1), "crete_db": round(crete, 1), "centre_hz": round(centre),
         "bandes_0_250_2k_6k_24k_pct": [round(100 * b) for b in bandes], "continu": round(float(np.abs(x.mean(axis=0)).max()), 5)}
    if boucle:
        d = np.abs(np.diff(x, axis=0))
        r["saut_raccord_sur_saut_99.9"] = round(float(np.abs(x[0] - x[-1]).max() / (np.percentile(d, 99.9) + 1e-9)), 2)
    else:
        r["debut_fin"] = [round(float(np.abs(x[0]).max()), 4), round(float(np.abs(x[-1]).max()), 4)]
    return r


def controle(dossier, demo):
    from PIL import Image
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    mesures, images, defauts = {}, [], []
    for nom, (fabs, boucle, st, rms, crete) in S.items():
        for k in range(len(fabs)):
            f = SORTIE / f"{nom}_{k}.wav"
            if not f.exists():
                defauts.append(f"{f.name} absent")
                continue
            x = lit(f)
            r = mesures[f.stem] = mesure(x, boucle)
            if r["crete_db"] > -.9:
                defauts.append(f"{f.stem} crête {r['crete_db']}")
            if boucle and r["saut_raccord_sur_saut_99.9"] > 1.2:
                defauts.append(f"{f.stem} raccord {r['saut_raccord_sur_saut_99.9']}")
            if abs(r["rms_db"] - rms) > 2.5:
                defauts.append(f"{f.stem} niveau {r['rms_db']} au lieu de {rms}")
            if k == 0:
                images.append(spectrogramme(x, f.stem, None, 560, 180))
    for p in range(math.ceil(len(images) / 12)):
        lot = images[p * 12:(p + 1) * 12]
        im = Image.new("RGB", (lot[0].width * 2, lot[0].height * 6), "black")
        for i, s in enumerate(lot):
            im.paste(s, ((i % 2) * s.width, (i // 2) * s.height))
        im.save(dossier / f"spectro_{p + 1}.png")
    (dossier / "mesures.json").write_text(json.dumps(mesures, indent=1), encoding="utf-8")
    total = sum(f.stat().st_size for f in SORTIE.glob("*.wav")) / 1e6
    print(f"[controle] {len(mesures)} fichiers, {total:.0f} Mo ; {len(defauts)} défauts")
    for d in defauts:
        print("  -", d)
    if demo:
        melange(dossier / "demo_bourbon_puis_jackson.wav")


def melange(chemin):
    """40 s : rue Bourbon le soir (0-20 s) puis place Jackson le jour (20-40 s), comme un promeneur les entendrait. Approximation hors Unreal."""
    n = n_(40)
    out = np.zeros((n, 2))
    rng = graine("demo")

    def pose2(nom, t0, t1, g_db, pan=0.0, k=0, fondu=1.2, boucle=True, t_fin_pan=None):
        x = lit(SORTIE / f"{nom}_{k}.wav")
        d = n_(t1 - t0)
        if boucle:
            reps = d // len(x) + 2
            x = np.tile(x, (reps, 1) if x.ndim > 1 else reps)[:d]
        else:
            x = x[:d]
        if x.ndim == 1:
            p = np.linspace(pan, pan if t_fin_pan is None else t_fin_pan, len(x))
            a = (p + 1) * np.pi / 4
            x = np.stack([x * np.cos(a), x * np.sin(a)], axis=1) * 1.2
        e = env(len(x), fondu, fondu) if boucle else np.ones(len(x))
        i = n_(t0)
        m = min(len(x), n - i)
        out[i:i + m] += x[:m] * e[:m, None] * db(g_db)

    # rue Bourbon, 21 h
    pose2("fond_bourbon_nuit", 0, 21, -1)
    pose2("fond_insectes_nuit", 0, 21, -8)
    pose2("fond_rues", 0, 21, -8)
    pose2("climatiseur", 0, 9, -9, -.8, 1)
    pose2("discussion_groupe", 4, 14, -6, .7, 1)
    pose2("solo_saxophone", 9, 21, -9, .5, 0, 3.0)
    for nom, g, boucle in (("voiture_moteur", -7, True), ("voiture_roulement", -5, True)):
        x = lit(SORTIE / f"{nom}_0.wav")
        d = n_(7)
        x = np.tile(x, 3)[:d]
        t = temps(d) - 3.5
        dist = np.sqrt((t * 4.0) ** 2 + 16)
        p = np.clip(t * 4.0 / dist, -1, 1)
        a = (p + 1) * np.pi / 4
        x = x * np.clip(4 / dist, 0, 1) * env(d, 1.0, 1.0) * db(g + 3)
        out[n_(11):n_(11) + d] += np.stack([x * np.cos(a), x * np.sin(a)], axis=1)
    for t0 in (3.1, 7.4, 16.2):
        x = tintement(rng, True)
        y = np.stack([x * .3, x], axis=1) * .03
        out[n_(t0):n_(t0) + len(y)] += y
    t = .8
    while t < 19.5:
        pose2("pas_brique", t, t + .5, -5, 0.0, int(rng.integers(10)), boucle=False)
        t += .56 + rng.normal(0, .012)
    # place Jackson, midi
    pose2("fond_place_jour", 19.5, 40, 0)
    pose2("fond_insectes_jour", 19.5, 40, -6)
    pose2("fond_feuillage", 19.5, 40, -4)
    pose2("fontaine", 19.5, 29, -5, -.6, 0, 3.0)
    for i, (inst, p) in enumerate((("trompette", .5), ("trombone", .25), ("saxophone", .35), ("souba", .45), ("caisse", .6), ("grosse_caisse", .2))):
        pose2("fanfare_" + inst, 26, 40, -6, p, 0, 4.0)
    pose2("cloches_quart", 20.3, 27, -8, -.2, 0, boucle=False)
    pose2("caleche_pas", 27, 38, -7, -.9, 0, 3.0, True, .1)
    pose2("caleche_roues", 27, 38, -10, -.9, 0, 3.0, True, .1)
    pose2("mule_ebrouement", 34, 35.5, -8, -.3, 0, boucle=False)
    pose2("pigeons_roucoulement", 22.5, 25, -6, .4, 0, boucle=False)
    pose2("pigeons_envol", 31, 34, -4, -.3, 1, boucle=False)
    pose2("pigeons_roucoulement", 37, 39.5, -6, -.5, 2, boucle=False)
    t = 20.2
    while t < 39.5:
        pose2("pas_dalle", t, t + .5, -5, 0.0, int(rng.integers(8)), boucle=False)
        t += .56 + rng.normal(0, .012)
    fin = env(n, .5, 1.5)
    out *= fin[:, None]
    g = .89 / max(np.abs(out).max(), 1e-9)
    out *= min(g, db(4))
    ecrit(chemin, out)
    spectrogramme(out, "demo : 0-20 s Bourbon le soir, 20-40 s Jackson le jour", chemin.with_suffix(".png"), 1200, 320)
    print("[controle] démonstration :", chemin, mesure(out, False))


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--controle" in args:
        controle(args[args.index("--controle") + 1], "--demo" in args)
    else:
        fabrique(args)
