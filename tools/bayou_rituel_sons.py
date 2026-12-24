"""Sons du rite de l'îlot (chantier M24), fabriqués par calcul : trois tambours et un hochet (boucle de 48 temps à 123,8 à la minute, la mesure des danses),
et le crépitement du grand feu. WAV 48 kHz dans assets/sons/bayou/ ; importés par unreal/scripts/bayou_rituel.py. Rythme inventé, graine fixe."""
import numpy as np

from bayou_sons import R, SR, bande, doux, echo, ecrit, env, filtre_c, lent, pose_c, t_

TEMPS = 11.633 / 24          # durée d'un temps : celle des clips de danse
N = 48


def peau(f, dur, att=.006, dec=.22, claque=.0, fm=.55):
    """Coup sur une peau tendue : fondamentale qui redescend, deux partiels, claquement de la main."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    fr = f * (1 + fm * np.exp(-t / .018))
    ph = 2 * np.pi * np.cumsum(fr) / SR
    x = np.sin(ph) * env(n, att, dec) + .34 * np.sin(1.59 * ph + 1) * env(n, att, dec * .45) + .16 * np.sin(2.31 * ph) * env(n, att, dec * .28)
    bruit = bande(R.normal(size=n), 400, 2400) * env(n, .003, .016)
    return x + bruit * (.14 + .6 * claque)


def bois(dur=.06):
    n = int(dur * SR)
    return (bande(R.normal(size=n), 1100, 2000) * 1.2 + .5 * np.sin(2 * np.pi * 940 * np.arange(n) / SR)) * env(n, .003, .012)


def hochet():
    n = int(.12 * SR)
    return bande(R.normal(size=n), 2800, 5200) * env(n, .018, .030)


def boucle():
    pas = TEMPS / 4                                        # doubles croches
    L = N * TEMPS
    x = np.zeros(int((L + 1.6) * SR))

    def pose(i, son, g):
        a = int(max(0, i * pas + R.uniform(-.006, .006)) * SR)
        x[a:a + len(son)] += son[:len(x) - a] * g * R.uniform(.86, 1.1)
    for mesure in range(N // 4):
        o = mesure * 16
        fin = mesure % 4 == 3
        # la grande mère : grave, peu de coups, des appels en fin de phrase
        for s, f, g in ((0, 74, 1.0), (6, 92, .6), (8, 74, .85), (11, 112, .5)) if not fin else ((0, 74, 1.0), (4, 92, .7), (8, 74, .9), (10, 112, .6), (12, 92, .75), (13, 112, .55), (14, 92, .8), (15, 74, .6)):
            pose(o + s, peau(f, .9, dec=.34, claque=.12 if g < .7 else 0), g)
        # le second : le balancement
        for s, g, c in ((2, .55, 0), (3, .42, .5), (6, .6, 0), (10, .55, 0), (11, .42, .5), (14, .6, 0)):
            pose(o + s, peau(138 if c == 0 else 176, .5, dec=.15, claque=c), g)
        # le petit et la baguette sur le fût : le fil régulier
        for s in (0, 3, 4, 7, 8, 10, 12, 15):
            pose(o + s, peau(232, .28, dec=.07, claque=.25, fm=.3), .30 if s % 4 else .42)
        for s in (0, 3, 6, 10, 12):
            pose(o + s, bois(), .10)
        for s in range(0, 16, 2):
            pose(o + s + .15, hochet(), .06 if s % 4 else .10)
    x = echo(doux(x, 4500), .4, 1.8)
    n = int(L * SR)
    x[:len(x) - n] += x[n:]                                # la queue retombe au début : boucle sans couture
    return x[:n]


def feu(L=23):
    """Grand feu : ronflement grave et craquements feutrés, calculés sur un cercle."""
    n = int(L * SR)
    x = filtre_c(R.normal(size=n), 60, 420) * .16 + filtre_c(R.normal(size=n), 700, 2000) * .025
    x *= .7 + .6 * lent(n, 4)
    for _ in range(int(L * 9)):
        d = R.uniform(.003, .018)
        m = int(d * 4 * SR)
        pose_c(x, bande(R.normal(size=m), R.uniform(700, 1500), R.uniform(2200, 4200)) * env(m, .0015, d * .3), R.integers(n), min(R.exponential(.3), .7))
    return filtre_c(x, 50, 5000)


if __name__ == "__main__":
    ecrit("rite_tambours", boucle(), -21, True, -4.)
    ecrit("rite_feu", feu(), -36, True, -6.)
