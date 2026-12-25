"""Sons des images dures, synthétisés (aucun enregistrement) : python tools/dur_sons.py [histoire/nom…]
Écrit des .wav mono 16 bits dans Data/histoires/<id>/sons/."""
import sys
import wave
from pathlib import Path

import numpy as np

R = 44100
HIST = Path(__file__).resolve().parents[1] / "unreal" / "VieuxCarre" / "Data" / "histoires"


def temps(d):
    return np.arange(int(d * R)) / R


def bande(x, f0, f1, ordre=2.0):
    """Filtre passe-bande doux par transformée de Fourier."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / R) + 1e-3
    G = 1 / np.sqrt(1 + (f0 / f) ** (2 * ordre)) / np.sqrt(1 + (f / f1) ** (2 * ordre))
    return np.fft.irfft(X * G, len(x))


def resonne(x, f, q):
    """Résonateur (deux pôles)."""
    n = len(x)
    X = np.fft.rfft(x, 2 * n)
    fr = np.fft.rfftfreq(2 * n, 1 / R)
    H = 1 / (1 - (fr / f) ** 2 + 1j * fr / (f * q))
    return np.fft.irfft(X * H, 2 * n)[:n] / q


def lent(n, hz, rng):
    """Courbe aléatoire lente dans [0, 1]."""
    k = max(2, int(n / R * hz) + 2)
    return np.interp(np.linspace(0, k - 1, n), np.arange(k), rng.random(k))


def enveloppe(t, attaque, chute):
    return np.clip(t / attaque, 0, 1) * np.exp(-np.clip(t - attaque, 0, None) / chute)


def pose(x, y, quand, gain=1.0):
    i = int(quand * R)
    n = min(len(y), len(x) - i)
    if n > 0:
        x[i:i + n] += y[:n] * gain


def norme(x, pic=.8):
    return x / (np.abs(x).max() + 1e-9) * pic


def fondu(x, d=.02):
    n = int(d * R)
    r = np.linspace(0, 1, n)
    x[:n] *= r
    x[-n:] *= r[::-1]
    return x


def boucle(x, d=.5):
    """Raccorde la fin au début."""
    n = int(d * R)
    r = np.linspace(0, 1, n)
    y = x[:-n].copy()
    y[:n] = x[:n] * np.sqrt(r) + x[-n:] * np.sqrt(1 - r)
    return y


def bulle(rng, f, d=.05):
    t = temps(d)
    return np.sin(2 * np.pi * np.cumsum(f * (1 + 2.2 * t / d)) / R) * enveloppe(t, .002, d / 4)


def clic(rng, f0, f1, d=.012):
    t = temps(d)
    return bande(rng.standard_normal(len(t)), f0, f1) * enveloppe(t, .0004, d / 4)


def chaise_craque(rng):
    x = np.zeros(int(2.4 * R))
    for debut, dur, v0, v1, g in ((.05, .55, 18, 70, 1.0), (1.05, .28, 55, 30, .55), (1.7, .4, 12, 34, .8)):
        t = debut
        while t < debut + dur:
            u = (t - debut) / dur
            pose(x, clic(rng, 200, 3500, .006), t, g * rng.uniform(.4, 1.0) * np.sin(np.pi * min(.95, u + .08)))
            t += 1 / (v0 + (v1 - v0) * u) * rng.uniform(.8, 1.25)
    y = resonne(x, 340, 14) + .7 * resonne(x, 790, 18) + .45 * resonne(x, 1650, 20) + .3 * x
    return norme(fondu(y), .7)


def mouches(rng, d=9.0):
    n = int(d * R)
    t = temps(d)
    x = np.zeros(n)
    for k in range(4):
        f = rng.uniform(175, 235) * (1 + .10 * (lent(n, 5, rng) - .5) + .025 * (lent(n, 40, rng) - .5))
        ph = np.cumsum(f) / R
        s = 2 * (ph % 1) - 1
        s = bande(s, 160, 3800, 1.5)
        pres = lent(n, .9, rng) ** 3                        # elles s'approchent, repartent
        vol = np.clip((lent(n, .6, rng) - .25) * 2, 0, 1)    # et se posent : silence
        x += s * (.12 + .88 * pres) * vol * (.8 + .2 * np.sin(2 * np.pi * rng.uniform(19, 31) * t))
    return norme(boucle(x), .55)


def fil_tire(rng):
    x = np.zeros(int(2.2 * R))
    pose(x, clic(rng, 900, 7000, .02), .08, .9)              # la peau cède
    pose(x, bulle(rng, 320, .06), .085, .35)
    n = int(1.25 * R)
    u = np.linspace(0, 1, n)
    grain = lent(n, 140, rng) ** 3
    frotte = bande(rng.standard_normal(n), 1400 , 6500) * grain * np.sin(np.pi * u) ** .6 * (.5 + u)
    pose(x, norme(frotte, .5), .28)
    pose(x, clic(rng, 300, 2500, .03), 1.62, .8)             # le noeud passe
    pose(x, bulle(rng, 210, .08), 1.63, .5)
    return norme(fondu(x), .65)


def voix_etouffee(rng, d, f0, tremble):
    """Un « mmm » bouche close : ce qui sort par le nez."""
    n = int(d * R)
    t = temps(d)
    f = f0 * (1 + .10 * np.sin(2 * np.pi * tremble * t) + .06 * (lent(n, 18, rng) - .5) - .12 * t / d)
    ph = np.cumsum(f) / R
    s = (2 * (ph % 1) - 1) + .15 * rng.standard_normal(n)
    s = resonne(s, 270, 6) + .25 * resonne(s, 1050, 9)
    return bande(s, 90, 1500, 2.5) * np.sin(np.pi * np.clip(t / d, 0, 1)) ** .7


def souffle_bouche_cousue(rng):
    x = np.zeros(int(7.0 * R))

    def nez(d, f0, f1):
        n = int(d * R)
        b = bande(rng.standard_normal(n), f0, f1)
        return norme(b * np.sin(np.pi * np.linspace(0, 1, n)) ** 1.3 * (.6 + .4 * lent(n, 14, rng)), 1)
    for debut, d, g in ((.2, .55, .5), (.95, .38, .65), (1.45, .30, .75)):       # inspirations par à-coups
        pose(x, nez(d, 700, 4200), debut, g * .45)
    pose(x, norme(voix_etouffee(rng, .9, 215, 8), 1), 1.95, .8)
    pose(x, nez(.9, 350, 2600), 3.05, .35)
    pose(x, nez(.45, 800, 4500), 4.25, .4)
    pose(x, norme(voix_etouffee(rng, 1.35, 250, 9.5), 1), 4.85, .65)
    pose(x, nez(.5, 500, 3000), 6.3, .3)
    return norme(fondu(x), .7)


def deglutition(rng):
    x = np.zeros(int(1.3 * R))
    pose(x, clic(rng, 700, 5000, .018), .06, .5)
    pose(x, bulle(rng, 180, .11), .22, .9)
    n = int(.22 * R)
    pose(x, bande(rng.standard_normal(n), 120, 700) * enveloppe(temps(.22), .05, .06), .26, 1.6)
    pose(x, bulle(rng, 420, .05), .43, .35)
    pose(x, clic(rng, 900, 6000, .02), .55, .3)
    return norme(fondu(x), .7)


def machoire(rng):
    x = np.zeros(int(2.0 * R))
    t = temps(.5)
    choc = np.sin(2 * np.pi * np.cumsum(95 * np.exp(-t * 7) + 35) / R) * enveloppe(t, .002, .09)
    pose(x, choc, .05, 1.0)
    pose(x, clic(rng, 250, 5000, .05), .05, 1.2)
    for _ in range(26):                                       # ça broie
        q = .09 + rng.random() ** 1.7 * .55
        pose(x, clic(rng, 400, rng.uniform(1800, 6000), rng.uniform(.006, .03)), q, rng.uniform(.25, .8) * (1 - q))
    for _ in range(14):
        pose(x, bulle(rng, rng.uniform(140, 420), rng.uniform(.03, .08)), .12 + rng.random() * .8, rng.uniform(.1, .35))
    n = int(1.4 * R)
    pose(x, bande(rng.standard_normal(n), 60, 900) * enveloppe(temps(1.4), .03, .35), .1, .5)
    return norme(fondu(x), .9)


def os_craque(rng):
    x = np.zeros(int(1.4 * R))
    for q, g in ((.05, 1.0), (.075, .6), (.41, .85), (.425, .4), (.445, .5)):
        pose(x, clic(rng, 700, 9000, .022), q, g)
        pose(x, resonne(np.concatenate([clic(rng, 100, 3000, .004), np.zeros(int(.12 * R))]), rng.uniform(380, 900), 9), q, g * 3)
    for _ in range(40):
        q = .08 + rng.random() * .9
        pose(x, clic(rng, 1500, 7000, .004), q, rng.uniform(.04, .22))
    return norme(fondu(x), .85)


def remous(rng, d=4.0):
    n = int(d * R)
    t = temps(d)
    x = bande(rng.standard_normal(n), 90, 1400, 1.2) * (.2 + lent(n, 7, rng) ** 2)
    x = norme(x, .5)
    for _ in range(170):
        pose(x, bulle(rng, rng.uniform(180, 900), rng.uniform(.015, .07)), rng.uniform(0, d - .1), rng.uniform(.03, .2))
    for q in (.15, .9, 1.5, 2.6):                             # les coups de queue
        pose(x, bande(rng.standard_normal(int(.6 * R)), 200, 5000) * enveloppe(temps(.6), .02, .13), q, rng.uniform(.25, .5))
    return norme(fondu(x * (1 - .5 * np.clip((t - d + 1.2) / 1.2, 0, 1)), .05), .85)


def souffle(rng):
    d = 2.8
    n = int(d * R)
    t = temps(d)
    env = np.clip(t / .15, 0, 1) * np.clip((d - t) / 1.2, 0, 1)
    siffle = bande(rng.standard_normal(n), 900, 4500, 2) * (.75 + .25 * lent(n, 25, rng))
    gronde = bande(rng.standard_normal(n), 35, 130, 3) * (.5 + .5 * np.sin(2 * np.pi * 22 * t))
    return norme(fondu((norme(siffle, .6) + norme(gronde, .8)) * env), .75)


def mijote(rng, d=9.0):
    n = int(d * R)
    x = norme(bande(rng.standard_normal(n), 2500, 8000), .05) + norme(bande(rng.standard_normal(n), 50, 260), .10)
    for _ in range(int(d * 16)):
        q = rng.uniform(0, d - .2)
        gros = rng.random() < .16
        pose(x, bulle(rng, rng.uniform(90, 200) if gros else rng.uniform(250, 700), rng.uniform(.09, .16) if gros else rng.uniform(.02, .05)), q, rng.uniform(.2, .5) if gros else rng.uniform(.06, .22))
    for _ in range(5):                                        # quelque chose de lourd remonte et cogne le bord
        q = rng.uniform(.5, d - 1)
        pose(x, clic(rng, 80, 600, .06), q, .5)
    return norme(boucle(x), .6)


def chambre_froide(rng, d=9.0):
    n = int(d * R)
    t = temps(d)
    x = sum(a * np.sin(2 * np.pi * f * t + p) for f, a, p in ((60, .5, 0), (120, .3, 1), (180, .12, 2), (240, .06, 3)))
    x = x * (.9 + .1 * np.sin(2 * np.pi * .7 * t)) + norme(bande(rng.standard_normal(n), 80, 1100, 1.5), .35)
    for q in (2.3, 5.9, 7.4):                                 # un crochet qui grince
        y = resonne(np.concatenate([clic(rng, 300, 5000, .004), np.zeros(int(.6 * R))]), rng.uniform(1500, 2300), 80)
        pose(x, norme(y, 1), q, .12)
    return norme(boucle(x), .45)


SONS = {
    "table_dressee": (chaise_craque, mouches, fil_tire, souffle_bouche_cousue, deglutition),
    "betes_arceneaux": (machoire, os_craque, remous, souffle, mouches),
    "ragout": (mijote, chambre_froide, mouches),
}


def ecrire(f, x):
    f.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(f), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(R)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    for histoire, sons in SONS.items():
        if not (HIST / histoire / "histoire.json").exists():          # histoire retirée
            continue
        for k, fn in enumerate(sons):
            if sys.argv[1:] and f"{histoire}/{fn.__name__}" not in sys.argv[1:]:
                continue
            f = HIST / histoire / "sons" / f"{fn.__name__}.wav"
            x = fn(np.random.default_rng(100 + k))
            ecrire(f, x)
            print(f"{histoire}/sons/{f.name} : {len(x) / R:.1f} s, niveau efficace {np.sqrt((x ** 2).mean()):.3f}")
