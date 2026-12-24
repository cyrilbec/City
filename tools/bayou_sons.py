"""Sons du bayou fabriqués par synthèse (aucun enregistrement) : WAV 48 kHz dans assets/sons/bayou/. Graines fixes ; importés par unreal/scripts/bayou.py (étape sons).

Parti pris : une ambiance douce et reposante. Peu d'énergie au-dessus de 4 kHz, attaques arrondies, réverbération de sous-bois sourde ; les fonds sont
calculés « sur un cercle » (événements, filtres et réverbération repliés) : la boucle n'a pas de raccord. Niveaux réglés à la sonie (BS.1770).
Les anciens fichiers sont dans assets/sons/bayou/avant/.

    python tools/bayou_sons.py                 tous les sons
    python tools/bayou_sons.py lamento envol   seulement ceux dont le nom contient un de ces mots
"""
import sys
import wave
from pathlib import Path

import numpy as np
from scipy import signal as sg

sys.path.insert(0, str(Path(__file__).resolve().parent))
from son_modeles import db, sonie

SR, D = 48000, Path(__file__).resolve().parent.parent / "assets" / "sons" / "bayou"
R = np.random.default_rng(12)
t_ = lambda d: np.arange(int(d * SR)) / SR


def bande(x, a, b, o=2):
    return sg.sosfilt(sg.butter(o, [a, b], "band", fs=SR, output="sos"), x)


def doux(x, f=3500, o=2):
    """Passe-bas : adoucit les aigus."""
    return sg.sosfilt(sg.butter(o, f, fs=SR, output="sos"), x, axis=0)


def env(n, att, dec):
    t = np.arange(n) / SR
    return np.clip(t / att, 0, 1) * np.exp(-np.maximum(0, t - att) / dec)


def echo(x, q=.25, d=1.6):
    """Réverbération de sous-bois : bruit décroissant, sourd, qui s'installe en 20 ms."""
    t = t_(d)
    r = R.normal(size=t.size) * np.exp(-t * 7 / d) * np.clip(t / .02, 0, 1)
    y = sg.fftconvolve(x, bande(r, 180, 2400))
    y *= q * np.abs(x).max() / (np.abs(y).max() + 1e-9)
    y[:len(x)] += x
    f = int(.3 * d * SR)
    y[-f:] *= np.linspace(1, 0, f) ** 2
    return y


# ------------------------------------------------------------------ outils « sur un cercle » : la fin rejoint le début
def filtre_c(x, bas=None, haut=None, o=2):
    """Filtre appliqué au spectre de la boucle entière (gabarit de Butterworth, sans déphasage)."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.ones_like(f)
    if haut:
        g /= np.sqrt(1 + (f / haut) ** (2 * o))
    if bas:
        g *= 1 - 1 / np.sqrt(1 + (f / bas) ** (2 * o))
    return np.fft.irfft(np.fft.rfft(x, axis=0) * (g if x.ndim == 1 else g[:, None]), len(x), axis=0)


def lent(n, f):
    """Variation lente et périodique, entre 0 et 1."""
    y = filtre_c(R.normal(size=n), haut=f, o=4)
    return (y - y.min()) / (np.ptp(y) + 1e-12)


def pose_c(x, son, i, gains=1.0):
    k = (int(i) + np.arange(len(son))) % len(x)
    x[k] += son[:, None] * gains if x.ndim > 1 else son * gains


def panor(p):
    return np.array([np.cos(p * np.pi / 2), np.sin(p * np.pi / 2)])


def echo_c(x, q=.3, d=1.8):
    """Réverbération repliée sur la boucle, différente à gauche et à droite."""
    y = x.copy()
    t = t_(d)
    for k in (0, 1):
        r = bande(R.normal(size=t.size) * np.exp(-t * 7 / d) * np.clip(t / .025, 0, 1), 180, 2200)
        h = np.fft.irfft(np.fft.rfft(x[:, k]) * np.fft.rfft(r, len(x)), len(x))
        y[:, k] += h * q * np.sqrt(np.mean(x ** 2)) / (np.sqrt(np.mean(h ** 2)) + 1e-12)
    return y


def ecrit(nom, x, son=-24., boucle=False, crete=-6.):
    """Sonie visée (LUFS environ), sans dépasser la crête ; les sons brefs commencent et finissent à zéro."""
    x = np.asarray(x, float)
    x = x - x.mean(axis=0)
    if not boucle:
        m = min(int(.004 * SR), len(x) // 4)
        f = np.ones(len(x))
        f[:m], f[-4 * m:] = np.linspace(0, 1, m), np.linspace(1, 0, 4 * m) ** 2
        x = x * (f if x.ndim == 1 else f[:, None])
    x = x * db(son - sonie(x, not boucle))
    x *= min(1., db(crete) / np.abs(x).max())
    D.mkdir(parents=True, exist_ok=True)
    y = np.round(x * 32767 + R.random(x.shape) - R.random(x.shape))
    with wave.open(str(D / (nom + ".wav")), "wb") as w:
        w.setnchannels(1 if x.ndim == 1 else 2), w.setsampwidth(2), w.setframerate(SR)
        w.writeframes(np.clip(y, -32768, 32767).astype("<i2").tobytes())
    print(nom, round(len(x) / SR, 1), "s", round(sonie(x, not boucle), 1), "LUFS")


# ------------------------------------------------------------------ bêtes
def rainette(f):
    """Rainette verte : « couac » nasillard, ici arrondi et lointain."""
    n = int(.19 * SR)
    t = np.arange(n) / SR
    p = sum(np.sin(2 * np.pi * 110 * k * t) / k for k in range(1, 30)) * .5 + R.normal(size=n) * .05
    return doux(bande(p, f * .85, f * 1.15) + .35 * bande(p, f * 2.3, f * 2.8), 2600) * np.sin(np.pi * t / t[-1]) ** 1.4


def grillon(f):
    """Grenouille-grillon : petit « toc » clair et rond."""
    n = int(.08 * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * f * t) * env(n, .009, .016) * np.clip((n / SR - t) / .012, 0, 1)


def choeur(L=47):
    n = int(L * SR)
    x = np.zeros((n, 2))
    for _ in range(20):
        g, p, per = 1 / R.uniform(1.3, 7), panor(R.uniform(.08, .92)), R.uniform(.34, .5)
        coup = doux(rainette(R.uniform(780, 1000)), 900 + 2600 * g)
        u = R.uniform(0, L)
        fin = u + L - 2
        while u < fin:
            serie = R.integers(6, 22)
            for j in range(serie):
                pose_c(x, coup, u * SR, p * g * R.uniform(.85, 1) * np.sin(np.pi * (j + 1) / (serie + 1)) ** .4)
                u += per * R.uniform(.97, 1.04)
            u += R.uniform(3, 12)
    for _ in range(9):
        g, p, f = .30 / R.uniform(1., 5), panor(R.uniform(0, 1)), R.uniform(2100, 2700)
        c, u = grillon(f), R.uniform(0, L)
        fin = u + L - 2
        while u < fin:
            per, serie = .36, R.integers(10, 22)
            for j in range(serie):
                pose_c(x, c, u * SR, p * g * np.sin(np.pi * (j + 1) / (serie + 1)) ** .5)
                u += per
                per = max(.11, per * .94)
            u += R.uniform(4, 14)
    return echo_c(filtre_c(x, 250, 3200), .45, 2.0)


def insectes_nuit(L=53):
    """Grillons des arbres et des champs, au loin : trilles ronds qui enflent et s'effacent, sans râpe de sauterelle."""
    n = int(L * SR)
    t = np.arange(n) / SR
    x = np.zeros((n, 2))
    for k in range(9):                                       # grillons des arbres : note tenue, hachée doucement
        f, p = round(R.uniform(2200, 2900) * L) / L, round(R.uniform(30, 44) * L) / L
        am = (.5 - .5 * np.cos(2 * np.pi * p * t)) ** 1.5
        vie = np.clip((lent(n, .09) - .3) / .5, 0, 1) ** 1.5
        x += (np.sin(2 * np.pi * f * t + R.uniform(0, 6)) * am * vie)[:, None] * panor(R.uniform(0, 1)) * (.8 / R.uniform(1, 4))
    for k in range(7):                                       # grillons des champs : « cri-cri » espacés
        f, per, g, p = R.uniform(3200, 3900), L / round(L / R.uniform(.7, 1.3)), .5 / R.uniform(1, 5), panor(R.uniform(0, 1))
        vie = lent(n, .07)
        for j in range(int(round(L / per))):
            v = vie[int(j * per * SR) % n]
            if v < .35:
                continue
            for q in range(3):
                pose_c(x, grillon(f * R.uniform(.995, 1.005)), (j * per + .045 * q + R.uniform(0, .004)) * SR, p * g * (v - .35))
    y = echo_c(filtre_c(x, 900, 4200), .6, 1.6)
    souffle = np.stack([filtre_c(R.normal(size=n), 1800, 3400) for _ in (0, 1)], 1)      # la multitude, très loin
    return y + souffle * np.sqrt(np.mean(y ** 2)) * .45 / np.sqrt(np.mean(souffle ** 2))


def cymbale(n, f, pouls):
    """Chant de cigale vu de loin : bande étroite autour de f, pulsée."""
    t = np.arange(n) / SR
    b = filtre_c(R.normal(size=n), f * .9, f * 1.1, 6)
    return b / np.abs(b).std() * (.75 + .25 * np.sin(2 * np.pi * pouls * t))


def insectes_jour(L=59):
    """Cigales lointaines dans la chaleur : un voile qui monte et redescend lentement, et quelques mouches d'eau."""
    n = int(L * SR)
    x = np.zeros((n, 2))
    for k in range(7):
        f, p = R.uniform(2900, 3900), round(R.uniform(2, 5) * L) / L
        t = np.arange(n) / SR
        vie = np.clip((lent(n, .08) - .35) / .5, 0, 1) ** 2
        houle = .75 + .25 * np.sin(2 * np.pi * p / 3 * t + R.uniform(0, 6))
        x += (cymbale(n, f, round(R.uniform(90, 130) * L) / L) * vie * houle)[:, None] * panor(R.uniform(0, 1)) * (1 / R.uniform(1, 3.5))
    air = np.stack([filtre_c(R.normal(size=n), 700, 1800) for _ in (0, 1)], 1)           # l'air chaud : un fond calme entre deux chants
    x = echo_c(filtre_c(x, 1500, 4300, 3), .7, 2.0)
    return x + air * np.sqrt(np.mean(x ** 2)) * .5 / np.sqrt(np.mean(air ** 2))


def cigale(L=8.):
    """Une cigale seule, à distance : entrée et sortie très progressives."""
    n = int(L * SR)
    u = np.linspace(0, 1, n)
    x = cymbale(n, R.uniform(3300, 3600), 110.) * np.sin(np.pi * u) ** 2.2 * (.8 + .2 * np.sin(2 * np.pi * 1.7 * L * u))
    return echo(doux(x, 4200, 4), .5, 2.0)


def feuillage(L=43):
    """Brise dans les feuilles et la mousse : souffle large et grave, froissements discrets."""
    n = int(L * SR)
    v = lent(n, .12)
    x = np.stack([filtre_c(R.normal(size=n), 120, 700, 2) * (.35 + .65 * v) + .42 * filtre_c(R.normal(size=n), 900, 2800, 2) * np.roll(v, int(.6 * SR)) ** 2 * (.7 + .3 * lent(n, 3)) for _ in (0, 1)], 1)
    return filtre_c(x, 80, 3800)


def ouaouaron(k):
    x = []
    for _ in range(2 + k * 2):
        d = R.uniform(.6, .8)
        t = t_(d)
        f = (96 - 12 * k) * (1 + .05 * np.sin(np.pi * t / d))
        s = sum(np.sin(2 * np.pi * h * np.cumsum(f) / SR) * a for h, a in ((1, .7), (2, 1.), (3, .6), (4, .22), (7, .1), (9, .1), (10, .07)))
        x += [s * np.sin(np.pi * t / d) ** 1.3 * (1 + .12 * np.sin(2 * np.pi * 27 * t)), np.zeros(int(R.uniform(.3, .5) * SR))]
    return echo(doux(np.concatenate(x), 1100), .35)


def heron():
    """Grand héron : « fraaank » rauque, adouci par la distance."""
    x = []
    for _ in range(2):
        t = t_(.4)
        ph = 2 * np.pi * np.cumsum(165 - 55 * t) / SR
        p = sum(np.sin(k * ph) / k for k in range(1, 22)) * (1 + .4 * np.sin(2 * np.pi * 38 * t)) + R.normal(size=len(t)) * .2
        x += [(bande(p, 450, 900) + bande(p, 1100, 1800) * .45) * np.sin(np.pi * t / t[-1]) ** .8, np.zeros(int(.35 * SR))]
    return echo(doux(np.concatenate(x), 2000), .5)


def siffle(notes, long=3.2):
    """Oiseau flûté : notes (instant, durée, fréquence de départ, d'arrivée) glissées, à l'attaque ronde."""
    x = np.zeros(int(long * SR))
    for u, d, f0, f1 in notes:
        t = t_(d)
        ph = 2 * np.pi * np.cumsum(f0 + (f1 - f0) * (t / d) + 14 * np.sin(2 * np.pi * 9 * t)) / SR
        s = (np.sin(ph) + .06 * np.sin(2 * ph)) * np.sin(np.pi * t / d) ** 1.6
        i = int(u * SR)
        x[i:i + len(s)] += s[:len(x) - i]
    return echo(doux(x, 4000), .5, 2.0)


def moqueur():
    notes, u = [], .05
    for _ in range(3):
        f, d, g = R.uniform(1700, 2800), R.uniform(.11, .2), R.uniform(.75, 1.3)
        for _ in range(R.integers(2, 4)):
            notes.append((u, d, f, f * g))
            u += d + .07
        u += R.uniform(.25, .45)
    return siffle(notes, u + .3)


def tourterelle():
    """Tourterelle triste : « hou-OUH, hou, hou »."""
    return siffle(((0, .35, 480, 560), (.36, .55, 650, 520), (1.25, .5, 530, 505), (2.05, .5, 525, 500), (2.85, .55, 520, 495)), 3.7)


def cardinal():
    u, notes = .05, []
    for _ in range(3):
        notes.append((u, .32, 2900, 1900))
        u += .46
    for _ in range(4):
        notes.append((u, .1, 2000, 2600))
        u += .16
    return siffle(notes, u + .4)


def envol(L=15.):
    """Des centaines d'aigrettes qui s'arrachent des branches : chaque oiseau est une suite de battements d'air sourds ; quelques cris."""
    y = np.zeros((int(L * SR), 2))
    w = int(.16 * SR)
    grains = []
    for k in range(24):
        q = np.linspace(0, 1, w)
        b = bande(R.normal(size=w), R.uniform(100, 160), R.uniform(480, 800)) * np.sin(np.pi * q ** .6) ** 2 + .08 * bande(R.normal(size=w), 1200, 3000) * np.exp(-((q - .35) / .12) ** 2)
        grains.append(b / np.abs(b).max())
    for k in range(260):
        u = 0. if k == 0 else 1.9 + R.uniform(0, 1) ** 1.3 * 3.4
        f, g, pan, dur = R.uniform(2.1, 2.9), R.uniform(.25, 1.) ** 2, R.uniform(.12, .88), R.uniform(3, 9)
        t = u
        while t < min(L - .3, u + dur):
            i, e = int(t * SR), g * np.exp(-(t - u) / 3.2) * R.uniform(.7, 1.)
            y[i:i + w] += grains[R.integers(24)][:, None] * e * np.array([np.sqrt(1 - pan), np.sqrt(pan)])
            t += 1 / (f * (1.25 if t - u < 1.5 else 1.)) * R.uniform(.94, 1.06)
    for k in range(20):
        h, i, pan = heron(), int(R.uniform(1.5, 9) * SR), R.uniform(.1, .9)
        h = sg.resample(h, int(len(h) * R.uniform(.75, 1.1)))[:len(y) - i]
        y[i:i + len(h)] += h[:, None] / np.abs(h).max() * R.uniform(.25, .9) * np.array([np.sqrt(1 - pan), np.sqrt(pan)])
    q = np.arange(len(y)) / SR
    return doux(y, 3000) * np.clip((L - q) / 4, 0, 1)[:, None]


def chouette():
    """Chouette rayée : huit notes, la dernière qui tombe."""
    x = np.zeros(int(4.2 * SR))
    for u, d, f in ((.0, .14, 330), (.32, .14, 335), (.62, .3, 360), (1.15, .32, 330), (1.9, .14, 330), (2.2, .14, 335), (2.5, .3, 365), (3.0, .75, 345)):
        t = t_(d)
        q = f * (1 - (.28 if d > .5 else .04) * (t / d) ** 2)
        s = np.sin(2 * np.pi * np.cumsum(q) / SR) + .1 * np.sin(4 * np.pi * np.cumsum(q) / SR)
        i = int(u * SR)
        x[i:i + len(s)] += s * np.sin(np.pi * np.clip(t / d, 0, 1)) ** .9
    return echo(x, .55, 2.6)


def pic():
    x = np.zeros(int(1.4 * SR))
    u = 0.
    for k in range(15):
        n = int(.06 * SR)
        c = (.5 * bande(R.normal(size=n), 500, 1100) + np.sin(2 * np.pi * 560 * np.arange(n) / SR)) * env(n, .004, .012) * np.sin(np.pi * (k + 2) / 18)
        i = int(u * SR)
        x[i:i + n] += c
        u += .068 - .001 * k
    return echo(doux(x, 1800), .7, 2.2)


# ------------------------------------------------------------------ eau, barque, cloche, trompette
def goutte(f, d):
    t = t_(d * 4)
    return np.sin(2 * np.pi * f * t * (1 + 1.2 * t)) * np.exp(-t / d) * np.clip(t / .004, 0, 1) * np.clip((d * 4 - t) / d, 0, 1)


def eau(L, dens, f0, f1):
    x = np.zeros(int(L * SR))
    for _ in range(int(L * dens)):
        pose_c(x, goutte(R.uniform(f0, f1), R.uniform(.014, .06)), R.integers(0, len(x)), R.uniform(.1, 1) ** 2)
    return x


def clapotis(L=21):
    """Eau qui lèche la coque : gouttes rondes et ressac lent, six vagues sur la boucle."""
    n = int(L * SR)
    vague = .5 + .5 * np.sin(2 * np.pi * 6 * np.arange(n) / n + 1.6 * np.sin(2 * np.pi * np.arange(n) / n))
    fond = filtre_c(R.normal(size=n), 180, 700) * (.25 + .75 * vague ** 2)
    g = eau(L, 26, 260, 950) * (.45 + .55 * vague)
    return filtre_c(g + fond * np.sqrt(np.mean(g ** 2)) * .8 / np.sqrt(np.mean(fond ** 2)), 90, 2200)


def plouf():
    x = np.zeros(int(1.6 * SR))
    x += bande(R.normal(size=len(x)), 200, 1400) * env(len(x), .025, .11) * .6
    x += .9 * eau(1.6, 45, 250, 750) * env(len(x), .06, .35)
    return echo(doux(x, 2200), .35)


def moteur(L=11):
    """Petit hors-bord au ralenti, feutré : explosions régulières, échappement noyé, clapot."""
    n = int(L * SR)
    t = np.arange(n) / SR
    f = 31 * (1 + .010 * np.sin(2 * np.pi * 8 / L * t) + .006 * np.sin(2 * np.pi * 25 / L * t))     # périodes entières sur la boucle
    ph = np.cumsum(f) / SR
    ph *= round(ph[-1]) / ph[-1]
    imp = np.zeros(n)
    k = np.flatnonzero(np.diff(np.floor(ph), prepend=-1))
    imp[k] = R.uniform(.85, 1.05, len(k)) * (1 + .1 * (np.arange(len(k)) % 2))
    c = env(int(.09 * SR), .003, .016)
    c = sum(c * np.sin(2 * np.pi * q * np.arange(len(c)) / SR) * a for q, a in ((74, 1.), (148, .6), (310, .18)))
    corps = np.fft.irfft(np.fft.rfft(imp) * np.fft.rfft(c, n), n)
    souffle = filtre_c(R.normal(size=n), 180, 800) * (.6 + .4 * np.sin(2 * np.pi * ph))
    return filtre_c(corps + .12 * souffle * corps.std() / souffle.std() + .15 * eau(L, 30, 150, 450), 40, 900)


def cloche(L=6.):
    """Petite cloche de chapelle, au son rond : partiels qui s'éteignent chacun à leur rythme, battant feutré."""
    t = t_(L)
    y = np.zeros_like(t)
    for q, a, d in ((.5, .6, 3.2), (1., 1., 2.2), (1.19, .5, 1.5), (1.5, .25, 1.1), (2., .35, .9), (2.51, .1, .5), (3.01, .08, .35)):
        y += a * np.sin(2 * np.pi * 392 * q * t + R.uniform(0, 6)) * np.exp(-t / d) * (1 + .08 * np.sin(2 * np.pi * (.7 + q) * t))
    y += .08 * bande(R.normal(size=t.size), 900, 2500) * np.exp(-t / .015)
    return echo(y * np.clip(t / .012, 0, 1) * np.clip((L - t) / 1.5, 0, 1), .25, 2.0)


def lamento():
    """Trompette seule des funérailles (M31), jouée doux : mélodie lente en ré mineur, composée ici ; souffle, vibrato, long écho sur l'eau."""
    notes = [(62, 2.2), (65, 1.1), (69, 3.0), (0, .7), (67, 1.0), (65, 1.0), (64, 2.4), (0, 1.0), (65, 1.1), (67, 1.1), (70, 2.6), (69, 1.0), (65, 1.0), (62, 3.2), (0, 1.4),
             (69, 1.8), (72, 1.2), (74, 3.4), (72, .9), (70, .9), (69, 2.6), (0, .8), (67, 1.2), (64, 1.2), (61, 1.4), (62, 4.0), (0, 3.0)]
    y = []
    for m, d in notes:
        n = int(d * SR)
        t = np.arange(n) / SR
        if not m:
            y.append(np.zeros(n))
            continue
        f = 440 * 2 ** ((m - 69) / 12)
        vib = 1 + .005 * np.sin(2 * np.pi * 4.8 * t) * np.clip((t - .35) / .5, 0, 1) - .012 * np.exp(-t / .09)          # la note est prise par dessous
        ph = 2 * np.pi * np.cumsum(f * vib) / SR
        e = np.clip(t / .2, 0, 1) ** 1.3 * np.clip((d - t) / .4, 0, 1) * (.75 + .25 * np.sin(np.pi * t / d))
        clair = .4 + .4 * e                                                     # plus fort, plus de cuivre
        x = sum(np.sin(k * ph) * (1.0 / k) * np.exp(-((k * f - 900) / 1100) ** 2) * clair ** (k - 1) for k in range(1, 13) if k * f < 6000)
        x += bande(R.normal(size=n), 900, 2500) * .012
        y.append(x * e)
    return echo(doux(np.concatenate(y), 2400), .6, 3.0)


# nom : (fabrique, sonie visée, boucle). L'ordre et les graines sont fixes : chaque son a la sienne.
SONS = {
    "bayou_grenouilles_0": (choeur, -30, True),
    "bayou_insectes_jour_0": (insectes_jour, -35, True),
    "bayou_insectes_nuit_0": (insectes_nuit, -33, True),
    "bayou_feuillage_0": (feuillage, -34, True),
    "bayou_clapotis_0": (clapotis, -29, True),
    "bayou_moteur_0": (moteur, -27, True),
    "bayou_ouaouaron_0": (lambda: ouaouaron(0), -22, False),
    "bayou_ouaouaron_1": (lambda: ouaouaron(1), -22, False),
    "bayou_heron_0": (heron, -25, False),
    "bayou_chouette_0": (chouette, -22, False),
    "bayou_pic_0": (pic, -27, False),
    "bayou_plouf_0": (plouf, -25, False),
    "bayou_cigale_0": (cigale, -30, False),
    "bayou_moqueur_0": (moqueur, -26, False),
    "bayou_tourterelle_0": (tourterelle, -26, False),
    "bayou_cardinal_0": (cardinal, -27, False),
    "bayou_envol_0": (envol, -21, False),
    "bayou_cloche_0": (cloche, -21, False),
    "bayou_lamento_0": (lamento, -19, False),
}

if __name__ == "__main__":
    import json
    ia = D / "ia_retenus.json"                      # ces sons viennent du générateur (tools/bayou_sons_tri.py) : --synthese pour les refaire ici
    pris = set() if "--synthese" in sys.argv or not ia.exists() else set(json.loads(ia.read_text(encoding="utf-8")))
    sys.argv = [x for x in sys.argv if x != "--synthese"]
    for i, (nom, (f, son, boucle)) in enumerate(SONS.items()):
        if nom in pris:
            continue
        if len(sys.argv) > 1 and not any(m in nom for m in sys.argv[1:]):
            continue
        R = np.random.default_rng(1200 + i)
        ecrit(nom, f(), son, boucle, -6. if son > -24 else -9.)
