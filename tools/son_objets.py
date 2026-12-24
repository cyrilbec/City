"""Objets, bêtes et machines de tools/synthese_sons.py : chaque son est un geste (chocs, frottements, souffles) plutôt qu'un bruit filtré.
Tout est mono et sec (à peine un écho de sol) : le moteur ajoute distance et réverbération."""
import math

import numpy as np
from scipy import signal

from son_modeles import (SR, TAU, Voix, au_loin, bande, bruit, bruit_g, bulle, bulles, cale, cale_moy, conversation, db, decroit, env, filtre_fft, filtre_g, gauche, grains,
                         impulsion, joint, lent, modes, n_, passe_bas, passe_haut, points, pose, reponse, reverb, table, temps, verre, VOYELLES)


# ------------------------------------------------------------------ pas
def _semelle(genre):
    """Modes d'une chaussure : toujours la même d'un pas à l'autre."""
    r = np.random.default_rng({"sandale": 11, "talon": 12, "basket": 13, "cuir": 14}[genre])
    lo, hi, tau = {"sandale": (260, 3200, .0075), "talon": (700, 5200, .0050), "basket": (120, 900, .0090), "cuir": (220, 2600, .0070)}[genre]
    return [(f, a, tau * (lo / f) ** .35) for f, a in zip(np.geomspace(lo, hi, 8) * r.uniform(.88, 1.12, 8), r.uniform(.35, 1, 8) / np.arange(1, 9) ** .4)]


SOLS = {  # durée du choc (s), modes du sol (Hz, gain, tau), grains : densité/s, bande, gain ; claquement
    "brique": (.0011, ((95, .6, .013), (210, .4, .008), (560, .40, .0055), (930, .42, .0045), (1450, .30, .0035), (2350, .16, .0025)), 900, (1800, 8500), .055, .5),
    "dalle": (.0009, ((85, .5, .012), (190, .33, .008), (640, .38, .0055), (1080, .40, .0045), (1700, .32, .0040), (3100, .18, .0030)), 420, (2200, 9500), .045, .6),
    "marbre": (.0006, ((110, .35, .011), (240, .25, .009), (720, .36, .0060), (1240, .42, .0060), (1950, .40, .0060), (3700, .28, .0045), (5600, .14, .0030)), 60, (3000, 9500), .02, .8),
    "bitume": (.0016, ((75, .6, .013), (160, .45, .009), (430, .34, .0055), (760, .32, .0040), (1200, .18, .0030)), 1300, (1500, 6500), .05, .32),
    "gravillon": (.0050, ((70, .5, .016),), 5200, (1100, 7500), .22, .05),
    "bois": (.0018, ((88, .8, .050), (142, .7, .040), (236, .6, .028), (395, .5, .018), (640, .42, .011), (1050, .34, .007), (1700, .22, .005), (2700, .12, .003)), 160, (1500, 6000), .03, .45),
    "herbe": (.0100, ((62, .5, .018),), 1700, (2400, 9000), .035, .0),
    "mouille": (.0014, ((95, .5, .013), (210, .35, .008), (560, .32, .0050), (930, .30, .0040), (1450, .2, .0035)), 700, (1500, 7000), .04, .45)}


def pas(rng, sol, chaussure="sandale", k=0):
    """Un pas : talon (choc de Hertz), déroulé qui frotte, avant du pied qui claque, tissu, puis la pointe qui quitte le sol."""
    n = n_(.52)
    x = np.zeros(n)
    choc, sol_m, dens, (glo, ghi), gg, claque = SOLS[sol]
    mou = {"sandale": 1.0, "talon": .55, "basket": 3.2, "cuir": .9}[chaussure]
    sem = [(f * rng.uniform(.96, 1.04), a * rng.uniform(.6, 1.3), t) for f, a, t in _semelle(chaussure)]
    dur = {"gravillon": .35, "herbe": .12}.get(sol, 1.0)
    t0, t1 = n_(.006), n_(.006 + rng.uniform(.085, .125))
    for i, g in ((t0, rng.uniform(.8, 1.1)), (t1, rng.uniform(.4, .75))):
        dc = choc * mou * rng.uniform(.75, 1.35) * (1 if i == t0 else 1.3)
        y = joint(modes([(f * rng.uniform(.97, 1.03), a * rng.uniform(.8, 1.2), t) for f, a, t in sol_m], .32, rng, dc),
                  .95 * dur * modes(sem, .09, rng, dc), impulsion(rng, dc * .6, .16 * claque / mou ** .5))
        pose(x, y, i, g, False)
    # l'avant de la sandale se rabat à plat : l'air chassé claque un peu
    m = n_(.012)
    pose(x, bande(rng.standard_normal(m), 700, 5500) * decroit(m, .0022, .0006), t1 + n_(.002), .16 * claque * rng.uniform(.5, 1.2) / mou, False)
    # frottement et grains : ils suivent la charge du pied (deux bosses), puis le départ de la pointe
    t = temps(n)
    ch = np.exp(-.5 * ((t - .03) / .018) ** 2) + .8 * np.exp(-.5 * ((t - .115) / .03) ** 2) + .16 * (t > .03) * (t < .3) + rng.uniform(.3, .8) * np.exp(-.5 * ((t - rng.uniform(.34, .38)) / .025) ** 2)
    x += gg * grains(rng, n, dens * ch, glo, ghi)
    if sol in ("gravillon", "herbe"):
        lo, hi, g = (500, 4000, .10) if sol == "gravillon" else (1800, 8500, .05)
        x += g * bande(rng.standard_normal(n), lo, hi) * ch * (.4 + .6 * lent(rng, n, 60))
    if sol == "mouille":
        x += .10 * bande(rng.standard_normal(n), 900, 7000) * ch ** 1.3 * (.5 + .5 * lent(rng, n, 80))
        x += .16 * bulles(rng, n, 260, (.5, 2.2), 1.4, np.clip(ch, 0, 1)) + .06 * grains(rng, n, 900 * np.exp(-.5 * ((t - .16) / .05) ** 2), 2500, 9000, (.0004, .0015))
    if sol == "bois" and rng.random() < .3:                         # une lame qui travaille
        g = grince(rng, .09, (60, 130), [(420, 1, .012), (760, .7, .009), (1350, .4, .006)])
        pose(x, g, t1 + n_(.03), .05, False)
    tissu = bruit_g(rng, n, points((200, -30), (900, -8), (3500, 0), (9000, -12))) * np.exp(-.5 * ((t - .19) / .07) ** 2) * (.5 + .5 * lent(rng, n, 25))
    x += .0045 * tissu
    x = filtre_g(x, points((30, -30), (80, -22 if sol != "bois" else -9), (180, -9 if sol != "bois" else -2), (420, 0), (20000, 0)))      # un si petit objet rayonne mal le grave
    return x * env(n, .0005, .07)


def grince(rng, duree, cadence, corps, forme=None):
    """Grincement : adhérence et glissement, suite de décrochements dont la cadence glisse, qui frappent les modes du bois ou du fer."""
    n = n_(duree)
    u = np.linspace(0, 1, n)
    c = cadence[0] + (cadence[1] - cadence[0]) * (forme(u) if forme else np.sin(np.pi * u) ** .8)
    c = c * (1 + .10 * gauche(rng, n, max(12, 3 / duree)))
    ph = np.cumsum(np.maximum(c, 5)) / SR
    k = np.nonzero(np.diff(np.floor(ph)))[0]
    x = np.zeros(n)
    x[k] = rng.uniform(.5, 1, len(k)) * np.sin(np.pi * u[k]) ** .5
    r = modes(corps, .12, rng, .0002)
    y = signal.fftconvolve(x, r)
    return y / (np.abs(y).max() + 1e-9)


# ------------------------------------------------------------------ mule et calèche
def _fers():
    r = np.random.default_rng(77)
    pieds = []
    for _ in range(4):                                              # corne creuse (clop), bras de fer (tinte à peine), sol
        c = r.uniform(620, 980)
        pieds.append([(c, 1, .0105), (c * r.uniform(1.75, 1.95), .75, .0075), (c * r.uniform(2.7, 3.0), .4, .0045), (r.uniform(2900, 3700), .22, .010), (r.uniform(4700, 6200), .12, .007),
                      (r.uniform(300, 420), .6, .012), (r.uniform(110, 160), .8, .016)])
    return pieds


FERS = _fers()


def sabot(rng, pied=0):
    """Pince puis talon (10 à 20 ms), ou l'inverse ; fer sur bitume, un peu de grattement au départ."""
    x = np.zeros(n_(.26))
    d = rng.uniform(.007, .02)
    for i, g in ((0, rng.uniform(.35, .7)), (d, 1.0)):
        p = [(f * rng.uniform(.96, 1.04), a * rng.uniform(.65, 1.25), t * rng.uniform(.85, 1.2)) for f, a, t in FERS[pied]]
        y = joint(modes(p, .14, rng, rng.uniform(.00025, .0005)), impulsion(rng, .0005, .35))
        pose(x, y, n_(.002 + i), g, False)
    t = temps(len(x))
    x += .10 * grains(rng, len(x), 900 * np.exp(-.5 * ((t - d - .012) / .012) ** 2) + 260 * np.exp(-.5 * ((t - .17) / .03) ** 2), 1800, 7000)
    return filtre_g(x, points((50, -28), (150, -13), (400, -3), (800, 0), (20000, 0)))


def caleche_pas(rng, k=0):
    """Mule au pas, quatre battues par foulée de 150 cm à 2,2 m/s (la vitesse des calèches du jeu) ; gourmettes et cuir au rythme du dos."""
    foulee, nf = 150 / 220, 24
    n = n_(foulee * nf)
    x = np.zeros(n)
    derive = np.cumsum(rng.normal(0, .004, nf))
    derive -= np.linspace(0, derive[-1], nf)
    for f in range(nf):
        for j, (g, pied) in enumerate(((1.0, 0), (.72, 1), (.92, 2), (.66, 3))):       # postérieur, antérieur, de chaque côté
            t = (f + j / 4 + (.022 if j % 2 else 0)) * foulee + derive[f] + rng.normal(0, .007)
            pose(x, sabot(rng, pied), n_(t), g * rng.uniform(.68, 1.12))
        for h in range(2):
            base = (f + h / 2 + .1) * foulee
            for _ in range(rng.poisson(3)):                         # chaînettes : petits maillons, serrés dans le temps
                fr = rng.uniform(2600, 5200)
                y = modes([(fr, 1, .02), (fr * 1.51, .6, .014), (fr * 2.37, .3, .008)], .12, rng, .0002)
                pose(x, y, n_(base + rng.gamma(2, .025)), .022 * rng.uniform(.2, 1) ** 1.5)
            if rng.random() < .3:                                   # cuir
                pose(x, grince(rng, rng.uniform(.06, .14), (70, 190), [(510, 1, .008), (930, .7, .006), (1700, .4, .004)]), n_(base + .1), .03 * rng.uniform(.4, 1))
    return reverb(x, rng, .35, .05, .006, 6000, True)


def caleche_roues(rng, k=0):
    """Roues cerclées de caoutchouc sur chaussée usée : grondement de caisse, joints et nids-de-poule, bois qui travaille, moyeu."""
    n = n_(23)
    tour = round(23 / 2.05) / 23                                     # un tour de grande roue : environ 2 s à 2,2 m/s
    t = temps(n)
    rug = np.maximum(.5 + .28 * gauche(rng, n, 5) + .12 * np.sin(TAU * tour * t), .08)
    x = .5 * bruit_g(rng, n, points((30, -12), (70, 0), (180, -3), (500, -12), (1500, -24), (6000, -38))) * rug
    x += .05 * grains_boucle(rng, n, 700, 900, 5200)
    caisse = [(74, 1, .05), (118, .9, .04), (187, .7, .03), (290, .5, .02), (450, .35, .014), (820, .2, .009)]
    for _ in range(46):
        c = [(f * rng.uniform(.95, 1.05), a * rng.uniform(.4, 1.2), ta) for f, a, ta in caisse]
        i, g = rng.integers(n), rng.uniform(.15, 1) ** 2
        pose(x, modes(c, .3, rng, .003), i, 1.3 * g)
        if rng.random() < .5:                                       # la ferrure répond au cahot
            f = rng.uniform(1400, 2600)
            pose(x, modes([(f, 1, .02), (f * 1.7, .6, .014), (f * 2.6, .4, .01)], .15, rng, .0004), i + n_(rng.uniform(.01, .05)), .10 * g)
    for _ in range(9):
        d = rng.uniform(.12, .4)
        pose(x, grince(rng, d, (60, rng.uniform(140, 320)), [(rng.uniform(380, 520), 1, .012), (rng.uniform(700, 1100), .8, .009), (1900, .4, .006)]), rng.integers(n), .07 * rng.uniform(.3, 1))
    return x


def grains_boucle(rng, n, dens, lo, hi, tau=(.0006, .003)):
    m = n_(.03)
    x = grains(rng, n + m, dens, lo, hi, tau)
    x[:m] += x[n:]
    return x[:n]


def ebrouement(rng, k):
    """Naseaux qui battent : le souffle ouvre et ferme les lèvres 25 à 15 fois par seconde."""
    n = n_(rng.uniform(.9, 1.4))
    t = temps(n)
    u = t / t[-1]
    f = np.interp(u, [0, .3, 1], [rng.uniform(20, 24), rng.uniform(26, 31), rng.uniform(12, 16)]) * (1 + .08 * gauche(rng, n, 9))
    p = (np.cumsum(f) / SR) % 1
    batt = np.maximum(np.sin(np.pi * np.minimum(p / .45, 1)), 0) ** .6
    s = bruit_g(rng, n, points((80, -10), (250, 0), (700, -2), (1500, -6), (4000, -13), (9000, -24)))
    x = s * (.12 + batt) + .5 * filtre_fft(batt - batt.mean(), 60, 500)
    x *= np.interp(u, [0, .06, .35, 1], [0, 1, .75, 0]) ** 1.2
    ins = n_(.35)
    y = np.zeros(n + ins)
    y[:ins] += .07 * bande(rng.standard_normal(ins), 500, 3500) * np.hanning(ins)
    y[ins:] += x
    return y


# ------------------------------------------------------------------ voitures, deux-roues, camion
def moteur(rng, k=0, cyl=4, fa=34.0, duree=17):
    """Quatre-temps au ralenti : une bouffée d'échappement par allumage, chaque cylindre un peu différent, jamais deux cycles pareils ;
    tube et silencieux en peigne, soupapes et injecteurs, ventilateur."""
    n = n_(duree)
    nb = int(round(fa * duree / cyl)) * cyl
    amp = np.tile(rng.uniform(.8, 1.15, cyl), nb // cyl) * (1 + .10 * rng.standard_normal(nb))
    pos = (np.arange(nb) + .02 * rng.standard_normal(nb) + np.tile(rng.uniform(-.02, .02, cyl), nb // cyl)) / nb * n
    tr = np.zeros(n)
    np.add.at(tr, pos.astype(int) % n, amp)
    f = np.fft.rfftfreq(n, 1 / SR)
    L = [2.7, 3.4, 2.1][k % 3]                                       # longueur de l'échappement
    bouffee = np.exp(-((f * .0042) ** 2))
    peigne = 1 / (1 - .55 * np.exp(-2j * np.pi * f * 2 * L / 420) * np.exp(-f / 900))
    ech = np.fft.irfft(np.fft.rfft(tr) * bouffee * peigne * g_silencieux(f), n)
    x = ech / ech.std()
    souffle = bruit_g(rng, n, points((60, -8), (200, 0), (900, -6), (4000, -18)))
    e = np.fft.irfft(np.fft.rfft(tr) * np.exp(-((f * .006) ** 2)), n)
    e = np.clip((e - e.min()) / (e.max() - e.min()), 0, 1)
    x += .35 * souffle * (.35 + 1.3 * e)
    tic = np.zeros(n)
    for m_ in (1, 2):
        q = (np.arange(nb * m_) + .3 + .04 * rng.standard_normal(nb * m_)) / (nb * m_) * n
        np.add.at(tic, q.astype(int) % n, rng.uniform(.3, 1, nb * m_))
    r = np.zeros(n)
    pose(r, modes([(1150, .5, .003), (2300, 1, .002), (3700, .8, .0016), (5600, .5, .0012)], .02, rng, .0001), 0)
    x += .5 * np.fft.irfft(np.fft.rfft(tic) * np.fft.rfft(r), n)
    x += .16 * bruit_g(rng, n, points((150, -6), (500, 0), (1500, -3), (5000, -14), (10000, -26)))
    return x * (1 + .04 * gauche(rng, n, .8))


def g_silencieux(f):
    return points((15, -10), (35, 0), (90, 0), (220, -4), (500, -9), (1200, -18), (4000, -38))(f)


def roulement(rng, k=0):
    """Pneus à petite vitesse : bosse vers 800 à 1 000 Hz, plaques d'égout et joints, gravillons."""
    n = n_(13)
    x = bruit_g(rng, n, points((40, -8), (100, -5), (300, -6), (800, 0), (1100, -1), (2200, -9), (5000, -20), (10000, -32))) * (1 + .13 * gauche(rng, n, 4))
    x += .16 * grains_boucle(rng, n, 500, 1200, 6000)
    for _ in range(6):
        i = rng.integers(n)
        for d, g in ((0, 1), (rng.uniform(.5, .7), .8)):            # avant puis arrière
            pose(x, modes([(68, 1, .03), (120, .8, .02), (240, .5, .012), (700, .2, .006)], .2, rng, .004), i + n_(d), 3 * g * rng.uniform(.3, 1))
    return x


def passage(rng, d=7.0, vit=7.0, dmin=5.0, moto=False):
    """Une voiture (ou une moto) entière, à 1 m, à faire défiler par Scene.passe."""
    n = n_(d)
    if moto:
        t = temps(n)
        reg = np.interp(t / t[-1], [0, .35, .38, .8, 1], [58, 105, 72, 112, 95]) * (1 + .01 * gauche(rng, n, 6))
        ph = np.cumsum(reg) / SR
        p = ph % 1
        s = np.exp(-p * 9) * np.where(np.floor(ph) % 2 == 0, 1, .72) + .25 * rng.standard_normal(n) * np.exp(-p * 5)
        s = filtre_g(s - s.mean(), points((20, -20), (60, 0), (180, 2), (450, -2), (1200, -9), (3500, -20), (9000, -34)))
        return cale(s, 80)
    r = np.resize(roulement(rng), n)
    m = np.resize(moteur(rng, int(rng.integers(3)), fa=round(rng.uniform(32, 60))), n)
    return cale(r, 62 + 30 * math.log10(vit / 5.5)) + cale(m, 54)


def camion(rng, k):
    """Diesel au ralenti (claquement de combustion), purge des freins à air, portière."""
    n = n_(9)
    x = np.resize(moteur(rng, 1, 6, 33 + 3 * k, 9), n)
    claq = np.zeros(n)
    nb = int(9 * (33 + 3 * k))
    np.add.at(claq, ((np.arange(nb) + .05 * rng.standard_normal(nb)) / nb * n).astype(int) % n, rng.uniform(.5, 1.2, nb))
    x = x / x.std() + .8 * signal.fftconvolve(claq, modes([(780, 1, .003), (1450, 1, .0025), (2300, .8, .002), (3600, .4, .0014)], .03, rng, .0002))[:n]
    x *= env(n, .5, .8)
    m = n_(1.1)
    t = temps(m)
    purge = bruit_g(rng, m, points((200, -22), (800, -8), (2500, 0), (7000, -1), (14000, -8))) * np.minimum(1, t / .012) * np.exp(-t / .22)
    pose(x, purge, n_(1.6 + k), 4.5, False)
    pose(x, purge[:n_(.25)] * env(n_(.25), .004, .1), n_(3.1 + k), 2.2, False)
    pose(x, portiere(rng), n_(5.6), 7, False)
    return x


def portiere(rng):
    x = np.zeros(n_(.5))
    pose(x, modes([(82, 1, .05), (135, .8, .035), (260, .5, .02), (520, .3, .012)], .4, rng, .004), n_(.03), 1, False)
    for d, g in ((.0, .3), (.028, .5), (.055, .25)):
        pose(x, modes([(1300, 1, .008), (2100, .8, .006), (3400, .5, .004)], .06, rng, .0003), n_(d), g * .5, False)
    return x


def klaxon(rng, k):
    """Deux avertisseurs à membrane (tierce), derrière un pâté de maisons."""
    x = np.zeros(n_(1.1))
    f1 = [415, 370, 440][k]
    t0 = 0
    for d in ((.55,), (.14, .3), (.8,))[k]:
        n = n_(d)
        t = temps(n)
        y = sum(np.sin(h * TAU * f * t * (1 + .0) + h * .4) / h ** .45 for f in (f1, f1 * 1.26) for h in range(1, 14) if h * f < 9000)
        pose(x, y * env(n, .012, .035), n_(t0), 1, False)
        t0 += d + .09
    return reverb(au_loin(x, 130, 1100), rng, 1.6, .9, .06, 2200)


def velo_sonnette(rng, k):
    """Timbre d'acier frappé par deux grelots entraînés par un pignon : deux coups de pouce."""
    x = np.zeros(n_(1.5))
    f = [2150, 2480, 1890][k]
    tau = [.28, .22, .34][k]
    def coup(g):
        p = []
        for r, a, ta in ((1, 1, 1), (2.44, .7, .5), (4.32, .4, .3), (6.4, .2, .18)):
            p += [(f * r, a, tau * ta), (f * r * 1.004, a * .6, tau * ta)]
        return joint(modes(p, 1.2, rng, .00012), impulsion(rng, .0002, .25)) * g
    for t0 in (.01, .30 + .05 * k):
        t = t0
        for j in range(int(rng.integers(5, 8))):
            pose(x, coup(rng.uniform(.4, 1)), n_(t), 1, False)
            t += .026 + .003 * j + rng.normal(0, .002)
    return x * env(len(x), 0, .3)


def velo_passage(rng, k):
    n = n_(3)
    t = temps(n)
    x = np.zeros(n)
    c = np.cumsum(np.full(n, [17.0, 23.0][k]) * (1 - .12 * t / 3)) / SR
    for j, i in enumerate(np.nonzero(np.diff(np.floor(c)))[0]):     # cliquets : deux ressorts décalés
        f = 3300 * (1 + .05 * (j % 2)) * rng.uniform(.98, 1.02)
        pose(x, modes([(f, 1, .0022), (f * 1.63, .7, .0016), (f * 2.4, .4, .001), (1150, .3, .003)], .02, rng, .00008), i, rng.uniform(.6, 1), False)
    x += .10 * bruit_g(rng, n, points((80, -8), (400, 0), (1500, -3), (5000, -12)))
    x += .05 * grains(rng, n, 500, 1500, 6500)
    d = np.sqrt(((t - 1.5) * 4.6) ** 2 + 1.3 ** 2)
    return x * 1.3 / d * env(n, .3, .5)


def diable_livraison(rng, k):
    """Diable sur trottoir de brique : un choc par joint (20 cm, deux roues), le plateau de tôle et les bouteilles répondent."""
    n = n_(5)
    x = np.zeros(n)
    v, t = rng.uniform(1.0, 1.4), .15
    tole = [(f, a * min(1, f / 700), ta) for f, a, ta in zip(np.geomspace(140, 3600, 14) * rng.uniform(.93, 1.07, 14), rng.uniform(.4, 1, 14), np.geomspace(.06, .012, 14))]
    while t < 4.6:
        for r in range(2):
            g = rng.uniform(.25, 1) ** 1.5
            pose(x, modes([(f, a * rng.uniform(.3, 1.2), ta) for f, a, ta in tole], .22, rng, .0008), n_(t + rng.uniform(0, .03)), g, False)
            for _ in range(rng.poisson(1.6 * g)):
                pose(x, verre(rng, "bouteille", .0002), n_(t + rng.uniform(.005, .09)), .35 * g * rng.uniform(.2, 1), False)
        t += .1 / v * rng.uniform(.85, 1.2) * 1.0
    x += .25 * bruit_g(rng, n, points((60, 0), (200, -4), (1000, -16), (4000, -26))) * (1 + .4 * gauche(rng, n, 9))
    return x * env(n, .25, .6)


def caisses_posees(rng, k):
    x = np.zeros(n_(2))
    fut = k == 3
    corps = [(f, a, ta) for f, a, ta in zip(np.geomspace(92, 1400, 9) * rng.uniform(.92, 1.08, 9), np.geomspace(1, .25, 9), np.geomspace(.05, .009, 9))]
    if fut:                                                         # fût d'inox vide
        corps = [(f, a, ta) for f, a, ta in zip((165, 290, 415, 640, 910, 1380, 2050, 3100), (1, .9, .8, .7, .5, .4, .3, .2), (.35, .3, .28, .2, .16, .12, .08, .05))]
    for t0, g in ((.05, 1), (.05 + rng.uniform(.07, .13), .45), (.05 + rng.uniform(.2, .3), .18)):
        pose(x, joint(modes(corps, 1.2 if fut else .4, rng, .0016), impulsion(rng, .0012, .3)), n_(t0), g, False)
        if not fut and k != 1:
            for _ in range(rng.poisson(9 * g)):
                pose(x, verre(rng, "bouteille", .0002), n_(t0 + rng.gamma(1.5, .02)), .4 * g * rng.uniform(.15, 1), False)
    t = temps(len(x))
    return x + .05 * grains(rng, len(x), 700 * np.exp(-.5 * ((t - .5) / .1) ** 2) * (rng.random() < .7), 1200, 6000)


def rideau_metal(rng, k):
    """Rideau de fer : les lames passent une à une sur l'arbre, la cadence suit le bras ; la butée fait sonner toute la tôle."""
    n = n_(3.4)
    x = np.zeros(n)
    tole = [(f, a * min(1, f / 800), ta) for f, a, ta in zip(np.geomspace(110, 5200, 26) * rng.uniform(.93, 1.07, 26), rng.uniform(.3, 1, 26) * np.geomspace(1, .5, 26), np.geomspace(.11, .012, 26))]
    fin = rng.uniform(2.0, 2.4)
    t = .05
    while t < fin:
        u = (t - .05) / (fin - .05)
        v = 7 + 24 * math.sin(math.pi * u) ** .8 * (1 - .45 * math.exp(-((u - .5) / .08) ** 2))       # deux tirées de bras
        pose(x, modes([(f * rng.uniform(.99, 1.01), a * rng.uniform(.2, 1.3), ta * .5) for f, a, ta in tole], .16, rng, .0005), n_(t), rng.uniform(.3, 1) * (.3 + v / 30), False)
        t += 1 / v * rng.uniform(.8, 1.25)
    x += .5 * filtre_g(rng.standard_normal(n), points((100, -14), (400, 0), (1500, 0), (5000, -8), (12000, -22))) * np.interp(temps(n), [0, .1, 1, fin, fin + .05], [0, .3, .5, .3, 0]) * (.3 + .7 * lent(rng, n, 30)) * .25
    pose(x, joint(modes([(f, a, ta * 2.2) for f, a, ta in tole], .9, rng, .0012), modes([(70, 2, .06), (126, 1.5, .05)], .4, rng, .004)), n_(fin + .04), 2.2, False)
    return x


BOIS = [(96, 1, .040), (171, .8, .030), (264, .7, .022), (418, .5, .015), (655, .35, .010), (1120, .2, .007), (1900, .12, .004)]


def loquet(rng):
    x = np.zeros(n_(.25))
    for d, g in ((0, .6), (rng.uniform(.03, .06), 1), (rng.uniform(.08, .12), .35)):
        f = rng.uniform(1300, 2100)
        pose(x, joint(modes([(f, 1, .010), (f * 1.58, .8, .008), (f * 2.41, .5, .006), (f * 3.4, .3, .004), (310, .6, .012)], .1, rng, .0002), impulsion(rng, .0003, .3)), n_(d), g, False)
    return x


def porte_bois(rng, k):
    x = np.zeros(n_(1.9))
    pose(x, loquet(rng), n_(.02), .35, False)
    d = [.55, .38, .7][k]
    forme = [lambda u: np.sin(np.pi * u), lambda u: u, lambda u: (1 - u) ** .7][k]
    pose(x, grince(rng, d, (45, [170, 120, 240][k]), [(430, 1, .018), (790, .9, .013), (1260, .6, .010), (2150, .4, .006), (3300, .15, .004)], forme), n_(.22), .20, False)
    t1 = .30 + d + rng.uniform(.05, .2)
    pose(x, joint(modes([(f * rng.uniform(.96, 1.04), a, ta * 1.5) for f, a, ta in BOIS], .6, rng, .003), impulsion(rng, .002, .15)), n_(t1), 1, False)
    pose(x, loquet(rng), n_(t1 + .015), .4, False)
    return reverb(x, rng, .5, .06, .008, 4000)


def volet_bois(rng, k):
    x = np.zeros(n_(1.3))
    pose(x, grince(rng, .22, (60, 150), [(620, 1, .010), (1150, .8, .008), (2400, .4, .005)]), n_(.02), .10 * (k != 2), False)
    t = .3
    for g in (1, rng.uniform(.25, .45), rng.uniform(.08, .16)):
        pose(x, joint(modes([(f * rng.uniform(1.15, 1.3), a, ta * .8) for f, a, ta in BOIS], .3, rng, .0014), impulsion(rng, .001, .2)), n_(t), g * (.7 if k % 2 else 1), False)
        t += rng.uniform(.07, .12)
    f = rng.uniform(1900, 2600)                                     # crochet de fer
    for _ in range(3):
        pose(x, modes([(f, 1, .03), (f * 1.8, .6, .02), (f * 2.9, .3, .012)], .2, rng, .0002), n_(t + rng.uniform(.03, .25)), .13 * rng.uniform(.4, 1), False)
    return x


def porte_clochette(rng, k):
    x = np.zeros(n_(2.0))
    f = [2650, 3120][k]
    def tin(g):
        p = []
        for r, a, ta in ((1, 1, .55), (1.0035, .7, .5), (2.61, .5, .22), (4.7, .25, .1)):
            p.append((f * r, a, ta))
        return modes(p, 1.5, rng, .00015) * g
    pose(x, loquet(rng), n_(.01), .25, False)
    t = .16
    for g in (1, .6, .8, .4, .3, .2):
        pose(x, tin(g * rng.uniform(.8, 1.1)), n_(t), .5, False)
        t += rng.uniform(.08, .19)
    pose(x, modes(BOIS, .4, rng, .005), n_(1.15), .5, False)
    return x


def balai_trottoir(rng, k):
    """Fibres raides sur brique : attaque sèche, traînée de milliers de micro-chocs, retour en l'air."""
    n = n_(5)
    x, t = np.zeros(n), rng.uniform(.05, .3)
    while t < 4.3:
        d = rng.uniform(.32, .5)
        m = n_(d)
        u = np.linspace(0, 1, m)
        e = u ** .35 * (1 - u) ** .9 * 2
        y = .5 * bruit_g(rng, m, points((300, -22), (1200, -8), (3500, 0), (7500, -2), (14000, -14))) * e * (.55 + .45 * lent(rng, m, 45)) + .28 * grains(rng, m, 5200 * e, 1800, 9500, (.0003, .0014))
        y[:n_(.05)] += .5 * bande(rng.standard_normal(n_(.05)), 500, 4000) * decroit(n_(.05), .010, .003)
        pose(x, y, n_(t), rng.uniform(.6, 1.1), False)
        t += d + rng.uniform(.25, .5)
    return x


def jet_eau(rng, k):
    n = n_(6)
    vise = .5 + .5 * lent(rng, n, 1.2)
    x = .8 * bruit_g(rng, n, points((100, -16), (400, -6), (1200, 0), (4000, -1), (9000, -6), (16000, -14))) * (.5 + .5 * vise) * (1 + .1 * gauche(rng, n, 30))
    x += .5 * bruit_g(rng, n, points((100, -6), (300, 0), (900, -6), (3000, -18))) * vise
    x += 1.1 * bulles(rng, n, 1500, (.4, 4), 1.2)
    return x * env(n, .25, .5)


# ------------------------------------------------------------------ table, cuisine
def tintement(rng, genre=None):
    """Un geste de table : verre posé, assiette, couvert contre assiette."""
    genre = genre or rng.choice(["verre", "assiette", "couvert", "couvert"])
    x = np.zeros(n_(1.8))
    v = verre(rng, genre, rng.uniform(.0002, .0006))
    pose(x, v * (1 if genre != "verre" else decroit(len(v), rng.uniform(.04, .3), .0)), n_(.002), 1, False)
    if genre != "couvert":
        pose(x, table(rng, rng.random() < .6), n_(.002), rng.uniform(.3, .9), False)
    for _ in range(rng.poisson(.8)):                                # rebond ou second objet
        pose(x, verre(rng, "couvert" if rng.random() < .6 else genre, .0003), n_(rng.uniform(.03, .22)), rng.uniform(.1, .5), False)
    return x


def verre_pose(rng, k):
    x = np.zeros(n_(.8))
    m = k % 2                                                       # table de métal, table de bois
    pose(x, table(rng, not m), n_(.004), 1 if not m else .8, False)
    v = verre(rng, "verre", .0006)
    pose(x, v * decroit(len(v), rng.uniform(.05, .12), 0), n_(.004), .5, False)
    t, g = .004, .4
    for _ in range(int(rng.integers(1, 4))):                        # le pied bascule avant de s'asseoir
        t += rng.uniform(.018, .045) * (1 if g > .3 else .6)
        v = verre(rng, "verre", .0008)
        pose(x, joint(.5 * v * decroit(len(v), .04, 0), .6 * table(rng, not m)), n_(t), g, False)
        g *= .5
    if k >= 2:
        for _ in range(3):
            pose(x, verre(rng, "glacon"), n_(rng.uniform(.03, .2)), .15, False)
    return x


def verres_trinquent(rng, k):
    x, t = np.zeros(n_(1.6)), .005
    for j in range(2 + k // 2):
        for v in range(2):                                          # les deux verres sonnent, chacun à sa hauteur
            pose(x, verre(rng, "verre", .00018), n_(t), rng.uniform(.5, 1) * .8 ** j, False)
        t += rng.uniform(.09, .28)
    return x


def vaisselle_cuisine(rng, k):
    n = n_(4)
    x = np.zeros(n)
    for _ in range(int(rng.integers(5, 9))):
        t0, sorte = rng.uniform(.05, 3.2), rng.integers(4)
        if sorte == 0:                                              # pile d'assiettes
            for j in range(int(rng.integers(3, 7))):
                pose(x, verre(rng, "assiette", .0005), n_(t0 + j * rng.uniform(.05, .11)), rng.uniform(.3, .8), False)
        elif sorte == 1:
            pose(x, joint(verre(rng, "casserole", .0007), .5 * table(rng, False)), n_(t0), rng.uniform(.5, 1), False)
        elif sorte == 2:                                            # poignée de couverts
            for _ in range(int(rng.integers(5, 12))):
                pose(x, verre(rng, "couvert", .0002), n_(t0 + rng.gamma(2, .04)), rng.uniform(.1, .5), False)
        else:
            pose(x, tintement(rng), n_(t0), rng.uniform(.4, .9), False)
    x += .012 * bruit_g(rng, n, points((80, 0), (300, -3), (2000, -12), (8000, -24)))
    return reverb(x, rng, .7, .28, .006, 6000)[:n_(4.6)] * env(min(n_(4.6), n + n_(.7) + 9999), .03, .5)[:n_(4.6)]


# ------------------------------------------------------------------ bêtes
def siffle(f, a, harm=(1, .06, .02), fs=SR):
    """Sifflement (syrinx presque sinusoïdale) : fréquence et amplitude par échantillon."""
    ph = TAU * np.cumsum(f) / fs
    return a * sum(h * np.sin((k + 1) * ph) for k, h in enumerate(harm))


def courbe(d, *pts):
    """Courbe lisse passant par (u, valeur) sur d secondes."""
    from scipy.interpolate import PchipInterpolator
    return PchipInterpolator([p[0] for p in pts], [p[1] for p in pts])(np.linspace(0, 1, n_(d)))


def moineau(rng, k=0, nb=None):
    """« Tchip » du moineau domestique : balayage très rapide en V renversé vers 3 à 5 kHz, riche en harmoniques, chaque oiseau ses deux ou trois types."""
    x = np.zeros(n_(2.1))
    types = []
    for _ in range(int(rng.integers(1, 4))):
        f = rng.uniform(2700, 4300)
        types.append((f, rng.uniform(1.15, 1.6), rng.uniform(.6, .85), rng.uniform(.05, .11), rng.uniform(.15, .5)))
    t, nb = .02, nb or int(rng.integers(2, 7))
    for j in range(nb):
        f, h, b, d, ou = types[j % len(types)]
        d *= rng.uniform(.9, 1.1)
        fr = courbe(d, (0, f), (ou, f * h * rng.uniform(.97, 1.03)), (1, f * b))
        u = np.linspace(0, 1, len(fr))
        y = siffle(fr, np.sin(np.pi * u ** .7) ** .8 * (1 + .3 * np.sin(TAU * 260 * u * d)), (1, .28, .12, .05))
        pose(x, y, n_(t), rng.uniform(.6, 1), False)
        t += d + rng.uniform(.10, .38)
        if t > 1.85:
            break
    return x


def moqueur(rng, k=0):
    """Oiseau moqueur : un motif répété deux à cinq fois, puis un autre tout différent."""
    x, t = np.zeros(n_(4.6)), .03
    while t < 3.6:
        elems = []
        for _ in range(int(rng.integers(1, 4))):
            sorte, f = rng.integers(5), math.exp(rng.uniform(math.log(1700), math.log(4600)))
            d = rng.uniform(.05, .17)
            if sorte == 0:
                fr = courbe(d, (0, f), (1, f * rng.uniform(.6, .85)))
            elif sorte == 1:
                fr = courbe(d, (0, f * .75), (.6, f), (1, f * 1.05))
            elif sorte == 2:                                        # trille
                m = np.arange(n_(d * 1.5)) / SR
                fr = f * (1 + .10 * np.sin(TAU * rng.uniform(35, 70) * m))
            elif sorte == 3:
                fr = courbe(d, (0, f), (.5, f * 1.35), (1, f * .95))
            else:
                fr = np.full(n_(d), f)
            u = np.linspace(0, 1, len(fr))
            a = np.sin(np.pi * u) ** .6
            y = siffle(fr, a, (1, .05, .02) if sorte != 3 else (1, .35, .22, .1))
            elems.append((y, rng.uniform(.015, .07)))
        g = rng.uniform(.6, 1)
        for _ in range(int(rng.integers(2, 6))):
            for y, p in elems:
                pose(x, y, n_(t), g * rng.uniform(.92, 1.05), False)
                t += len(y) / SR + p * rng.uniform(.93, 1.07)
            t += rng.uniform(.03, .07)
            if t > 3.9:
                break
        t += rng.uniform(.15, .4)
    return x


def tourterelle(rng, k):
    """Tourterelle triste : « ou-OUU, ou, ou, ou », presque pure, vers 500 Hz."""
    x, t = np.zeros(n_(4.2)), .03
    f = [495, 520, 470][k]
    for d, a, b, c, g, p in ((.28, .93, 1.0, 1.02, .5, .0), (.42, 1.05, 1.27, 1.0, .9, .28), (.42, .98, 1.01, .97, 1, .24), (.40, .97, 1.0, .96, .85, .26), (.38, .96, .99, .94, .6, 0)):
        d *= rng.uniform(.93, 1.07)
        fr = courbe(d, (0, f * a), (.4, f * b), (1, f * c)) * (1 + .003 * gauche(rng, n_(d), 20))
        u = np.linspace(0, 1, len(fr))
        pose(x, siffle(fr, np.sin(np.pi * u) ** .9, (1, .05, .015)) + .015 * bande(rng.standard_normal(len(fr)), 300, 1500) * np.sin(np.pi * u), n_(t), g, False)
        t += d + p
    return x


def roucoulement(rng, k):
    """Pigeon biset : jabot gonflé, voix grave roulée, « rou-ou-crrou »."""
    x, t = np.zeros(n_(2.8)), .02
    f0 = rng.uniform(270, 345)
    motifs = [((.25, .9, 0), (.75, 1.25, 1), (.3, .95, 0)), ((.55, 1.15, 1), (.55, 1.2, 1)), ((.2, .9, 0), (.2, .95, 0), (.8, 1.3, 1))][k % 3]
    for d, h, roule in motifs:
        d *= rng.uniform(.88, 1.12)
        fr = courbe(d, (0, f0 * .92), (.45, f0 * h), (1, f0 * .9)) * (1 + .006 * gauche(rng, n_(d), 25))
        m = len(fr)
        u, tt = np.linspace(0, 1, m), temps(m)
        am = 1.0
        if roule:                                                   # roulement : 20 à 26 battements par seconde qui ferment presque le son
            r = np.cumsum(np.interp(u, [0, 1], [rng.uniform(24, 28), rng.uniform(17, 20)])) / SR
            am = .18 + .82 * (.5 - .5 * np.cos(TAU * r)) ** .8
            fr = fr * (1 + .05 * (am - .5))
        y = siffle(fr, am * np.sin(np.pi * u) ** .6, (1, .22, .10, .04)) + .05 * bande(rng.standard_normal(m), 250, 1400) * am * np.sin(np.pi * u)
        pose(x, y, n_(t), rng.uniform(.8, 1), False)
        t += d + rng.uniform(.03, .10)
    return x


def envol(rng, k):
    """Pigeons qui décollent : claquements d'ailes (10 par seconde), sifflement des rémiges, éloignement."""
    n = n_(3)
    x = np.zeros(n)
    for _ in range([2, 5, 8, 3][k]):
        t, per, g = rng.uniform(.02, .5), rng.uniform(.088, .11), rng.uniform(.4, 1)
        for j in range(int(rng.integers(12, 24))):
            m = n_(per * .8)
            u = np.linspace(0, 1, m)
            f = 900 * math.exp(-j / 30)
            y = bruit_g(rng, m, points((60, -2), (180, 0), (f, -5), (4 * f, -20), (12000, -40))) * np.sin(np.pi * u ** .6) ** 2
            if j < 7:                                               # les ailes se touchent au-dessus du dos
                q = n_(.012)
                y[:q] += 2.2 * bande(rng.standard_normal(q), 500, 5500) * decroit(q, .0018, .0004) * rng.uniform(.3, 1)
            y += .12 * np.sin(TAU * np.cumsum(1500 + 700 * np.sin(np.pi * u)) / SR) * np.sin(np.pi * u) ** 3 * (.5 + .5 * rng.random())
            pose(x, y, n_(t), g / (1 + .16 * j), False)
            t += per * (1 + .008 * j) * rng.uniform(.96, 1.04)
    return x


def mouette(rng, k):
    """Mouette atricille : « ha-ha-ha » nasal, chaque cri monte vite et retombe ; harmoniques forts."""
    x, t = np.zeros(n_(3)), .02
    f0 = rng.uniform(820, 980)
    for j in range([5, 8, 3][k]):
        d = rng.uniform(.13, .19) if k != 2 else rng.uniform(.35, .5)
        fr = courbe(d, (0, f0 * .82), (.3, f0 * 1.12), (.7, f0 * 1.02), (1, f0 * .74)) * (1 + .015 * gauche(rng, n_(d), 60))
        u = np.linspace(0, 1, len(fr))
        ph = TAU * np.cumsum(fr) / SR
        y = sum(points((700, -8), (1700, 0), (3000, -3), (5000, -10), (9000, -26))(np.array([h * f0]))[0] * np.sin(h * ph + h * h) for h in range(1, 10)) * np.sin(np.pi * u ** .8) ** .5
        y *= 1 + .25 * gauche(rng, len(y), 90)
        pose(x, y, n_(t), 1 - .06 * j, False)
        t += d + rng.uniform(.05, .10) * (1 + .1 * j)
        if t > 2.7:
            break
    return x


def chien_lointain(rng, k):
    """Chien derrière un mur : aboiements graves ou aigus, voisement rauque, conduit court."""
    v = Voix(rng, "M", .95)
    v.f0, v.k, v.eraille, v.souffle, v.gigue = [260, 430, 340][k], [1.0, 1.35, 1.15][k], True, .22, .03
    x, t = np.zeros(n_(2.6)), .03
    for j in range([3, 4, 2][k]):
        T = int(rng.uniform(.13, .2) * 200)
        u = np.linspace(0, 1, T)
        f0 = v.f0 * np.interp(u, [0, .25, 1], [.8, 1.35, .7]) * rng.uniform(.93, 1.07)
        F = np.stack([np.interp(u, [0, .35, 1], [420, 800, 520]), np.interp(u, [0, .35, 1], [1000, 1350, 1050]), np.full(T, 2450.)], axis=1)
        y = v.rend(rng, F, np.sin(np.pi * u ** .6) ** .5, .7 * np.exp(-u * 6), np.zeros(T), np.tile((3000., 2000.), (T, 1)), f0)
        pose(x, y, n_(t), rng.uniform(.8, 1), False)
        t += T / 200 + rng.choice([rng.uniform(.12, .22), rng.uniform(.4, .7)])
    return reverb(filtre_g(au_loin(x, 60), points((100, -3), (500, 0), (1200, -5), (3000, -15), (8000, -34))), rng, 1.0, .8, .03, 3000)


def chat_miaule(rng, k):
    v = Voix(rng, "F", .3)
    v.f0, v.k, v.eraille, v.souffle = [560, 640][k], 1.5, False, .05
    d = [.62, .85][k]
    T = int(d * 200)
    u = np.linspace(0, 1, T)
    f0 = v.f0 * np.interp(u, [0, .3, .7, 1], [.9, 1.22, 1.1, .72])
    F = np.stack([np.interp(u, [0, .15, .45, 1], [260, 420, 760, 400]), np.interp(u, [0, .15, .45, 1], [2100, 1900, 1250, 900]), np.full(T, 2500.)], axis=1)
    x = v.rend(rng, F, np.interp(u, [0, .1, .5, .85, 1], [0, .6, 1, .4, 0]), np.zeros(T), np.zeros(T), np.tile((3000., 2000.), (T, 1)), f0)
    return filtre_g(x, points((300, 0), (1800, 0), (2800, -7), (4500, -16), (9000, -30)))


# ------------------------------------------------------------------ insectes
def _cymbale(rng, n, f, pouls, q=11):
    """Timbale de cigale : chaque clic excite une cavité amortie (fréquence f, facteur q) ; le train de clics fait la rugosité du chant."""
    ph = np.cumsum(pouls) / SR
    k = np.nonzero(np.diff(np.floor(ph)))[0]
    t = np.zeros(n)
    t[k] = rng.uniform(.75, 1.1, len(k))
    m = n_(.004)
    tt = temps(m)
    r = np.exp(-math.pi * f / q * tt) * np.sin(TAU * f * tt)
    r += .55 * np.roll(r, n_(.0011))                                # les plis de la timbale cèdent l'un après l'autre
    return passe_haut(signal.fftconvolve(t, r)[:n], f * .62, 4) + .25 * np.sqrt(np.mean(t ** 2)) * bruit(rng, n, 0, f * .92, f * 1.08)


def cigale_seule(rng, k=0, d=7.0):
    """Une cigale (Neotibicen) : départ hésitant, montée, tenue qui pulse une à cinq fois par seconde selon l'espèce, chute."""
    n = n_(d)
    t = temps(n)
    u = t / t[-1]
    f = [4600, 6800, 5600][k % 3] * rng.uniform(.95, 1.05)
    pouls = np.interp(u, [0, .25, .85, 1], [150, 215, 220, 140]) * (1 + .01 * gauche(rng, n, 8))
    x = _cymbale(rng, n, f, pouls)
    lenteur = [1.6, 0, 5.0][k % 3]
    if lenteur:
        r = np.cumsum(lenteur * np.interp(u, [0, 1], [.9, 1.12])) / SR
        x *= .35 + .65 * (.5 - .5 * np.cos(TAU * r)) ** .7
    return x * np.interp(u, [0, .12, .4, .82, .95, 1], [.02, .15, .85, 1, .3, 0]) ** 1.3


def grillon(rng, n, genre):
    """Un chanteur de nuit sur toute la boucle : grillon des champs, grillon des arbres (trille continu), katydide (« ka-ti-did »)."""
    dur = n / SR
    x = np.zeros(n)
    t = temps(n)
    if genre == "arbre":
        f, p = rng.uniform(2900, 3600), rng.uniform(42, 58)
        p = round(p * dur) / dur
        am = np.clip(np.sin(TAU * p * t), 0, 1) ** .8
        x = np.sin(TAU * round(f * dur) / dur * t + .5 * lent(rng, n, 3)) * am * (.75 + .25 * lent(rng, n, .4))
        return x * (lent(rng, n, .06) > .22).astype(float) if rng.random() < .4 else x
    if genre == "champs":
        f, nb, per = rng.uniform(4200, 5100), int(rng.integers(3, 5)), dur / round(dur / rng.uniform(.38, .75))
        m = n_(.017)
        w = np.arange(m) / m
        for j in range(int(round(dur / per))):
            if rng.random() < .03:
                continue
            for q in range(nb):
                y = np.sin(TAU * np.cumsum(f * (1.012 - .03 * w)) / SR) * np.sin(np.pi * w) ** 1.2 * (.7 + .3 * q / nb)
                pose(x, y, n_(j * per + .031 * q + rng.normal(0, .0015)))
        return x
    j = rng.uniform(0, 1)                                           # katydide : râpe de 2 à 6 kHz, deux ou trois syllabes
    while j < dur - .5:
        for q in range(int(rng.integers(2, 4))):
            m = n_(rng.uniform(.10, .14))
            w = np.arange(m) / m
            pose(x, _cymbale(rng, m, 3300, np.full(m, 210.0), 4) * np.sin(np.pi * w ** .7) ** .6, n_(j + q * .19))
        j += rng.uniform(.75, 1.3) if rng.random() < .9 else rng.uniform(2, 6)
    return x


# ------------------------------------------------------------------ eau, vent, ciel
def fontaine(rng, n=None):
    """Fontaine de la place : nappe qui retombe dans la vasque, bulles de Minnaert de 0,5 à 5 mm, éclaboussures."""
    n = n or n_(31)
    x = 1.0 * bruit_g(rng, n, points((80, -14), (250, -5), (600, 0), (1800, -2), (5000, -7), (12000, -17))) * (1 + .10 * gauche(rng, n, 5) + .06 * gauche(rng, n, 25))
    x += 1.7 * bulles(rng, n, 1400, (.45, 5), 1.25, .4 + .6 * lent(rng, n, 3))
    return x


def fontaine_cour(rng):
    """Filet d'eau dans une vasque de pierre : glouglou irrégulier, gouttes au bord."""
    n = n_(29)
    dens = np.clip(.35 + .3 * gauche(rng, n, 4), .03, 1)
    x = 1.1 * bulles(rng, n, 420, (.7, 4.5), .7, dens, .12)
    x += .10 * bruit_g(rng, n, points((200, -14), (800, 0), (3000, -3), (9000, -13))) * (.5 + dens)
    for _ in range(38):
        pose(x, goutte(rng), rng.integers(n), .7 * rng.uniform(.3, 1))
    return reverb(x, rng, .5, .12, .006, 6000, True)


def goutte(rng, r=None):
    """Goutte dans une flaque : claquement de l'impact, silence de 15 à 30 ms, puis la bulle qui chante en montant."""
    x = np.zeros(n_(.3))
    pose(x, impulsion(rng, .0004, .25), 0, 1, False)
    r = r or rng.uniform(1.1, 2.8) * 1e-3
    pose(x, bulle(rng, r, rng.uniform(.05, .25)), n_(rng.uniform(.012, .03)), 1, False)
    if rng.random() < .3:
        pose(x, bulle(rng, r * rng.uniform(.4, .7), .1), n_(rng.uniform(.04, .09)), .4, False)
    return x


def goutte_clim(rng, k):
    """Condensat d'un climatiseur : goutte sur brique mouillée (0), dans une flaque (1), sur tôle (2)."""
    if k == 2:
        return joint(modes([(rng.uniform(420, 560), 1, .03), (980, .7, .02), (1730, .5, .013), (2900, .3, .008)], .3, rng, .0012), impulsion(rng, .0008, .3))
    if k == 1:
        return goutte(rng, .0021)
    x = np.zeros(n_(.12))
    pose(x, impulsion(rng, .0011, 1), 0, 1, False)
    t = temps(len(x))
    return x + .2 * grains(rng, len(x), 2200 * np.exp(-t / .012), 2500, 9000, (.0003, .001))


def g_feuilles(palme=False):
    return points((150, -26), (500, -14), (1500, -5), (3500, 0), (6500, -3), (12000, -13)) if not palme else points((200, -22), (900, -4), (2200, 0), (5000, -4), (12000, -16))


def feuillage(rng, n, rafale):
    """Vent dans les chênes : le niveau monte comme la puissance du vent, les feuilles se touchent (chocs brefs), le bois reste muet."""
    v = .5 + .5 * rafale
    x = bruit_g(rng, n, g_feuilles()) * v ** 1.9 * (1 + .14 * gauche(rng, n, 9))
    return x + .02 * grains_dens(rng, n, 1500 * v ** 3, 2200, 9500, (.0004, .0022))


def grains_dens(rng, n, dens, lo, hi, tau):
    m = n_(.02)
    x = grains(rng, n + m, np.append(dens, dens[:m]), lo, hi, tau)
    x[:m] += x[n:]
    return x[:n]


def rafales(rng, n, base=.15, nb_s=.09):
    """Force du vent (0..1) : rafales de 4 à 12 s, montée plus rapide que la chute."""
    r = np.full(n, base) * (1 + .3 * gauche(rng, n, .4))
    for _ in range(max(int(n / SR * nb_s), 2)):
        m = n_(rng.uniform(4, 12))
        u = np.linspace(0, 1, m)
        pose(r, u ** .8 * (1 - u) ** 1.5 * 3.1, rng.integers(n), rng.uniform(.25, .95))
    return np.clip(r, .03, 1.2)


def pluie_tole(rng, n, dens, sorte=0):
    """Pluie sur galerie : chaque goutte frappe un panneau de tôle ondulée (ou une planche) ; douze panneaux aux modes différents."""
    x = np.zeros(n)
    f = np.fft.rfftfreq(n, 1 / SR)
    X = np.zeros(len(f), complex)
    for p in range(12):
        tr = np.zeros(n)
        nb = rng.poisson(dens / 12 * n / SR)
        np.add.at(tr, rng.integers(0, n, nb), rng.pareto(2.5, nb).clip(0, 6) + .15)
        if sorte == 0:
            fr = np.geomspace(230, 5200, 16) * rng.uniform(.9, 1.1, 16)
            m = [(q, rng.uniform(.3, 1) * (q / 900) ** -.25, .013 * (230 / q) ** .25 * rng.uniform(.7, 1.3)) for q in fr]
        else:
            fr = np.geomspace(150, 2600, 9) * rng.uniform(.9, 1.1, 9)
            m = [(q, rng.uniform(.3, 1) * (q / 400) ** -.4, .008 * (150 / q) ** .4) for q in fr]
        r = np.zeros(n)
        pose(r, modes(m, .12, rng, .0004 if sorte == 0 else .0008), 0)
        X += np.fft.rfft(tr) * np.fft.rfft(r) * rng.uniform(.4, 1)
    return np.fft.irfft(X, n)


def pluie_galerie(rng, k):
    n = n_([31, 37][k])
    a = 1 + .22 * gauche(rng, n, .5)
    x = pluie_tole(rng, n, [900, 1500][k], k)
    x = x / x.std() * a
    x += .30 * bruit_g(rng, n, points((150, -14), (600, -4), (2500, 0), (7000, -4), (14000, -14))) * a
    b = [(f0, rng.uniform(.33, .8), rng.uniform(.4, 1)) for f0 in range(6)]          # gouttes du bord : chacune sa cadence
    for i, per, g in b:
        t = rng.uniform(0, per)
        while t < n / SR:
            pose(x, goutte(rng), n_(t), 3.2 * g * rng.uniform(.5, 1))
            t += per * rng.gamma(5, .2)
    return x


def pluie(rng, n, forte):
    """Pluie de rue : nappe lointaine, impacts proches sur pavé et bitume, bulles des flaques."""
    a = 1 + .12 * gauche(rng, n, .7)
    x = .5 * bruit_g(rng, n, points((80, -22 if not forte else -12), (300, -12 if not forte else -6), (1000, -5), (3000, 0), (7000, -5), (15000, -15))) * a
    x += .18 * grains_dens(rng, n, (1400 if not forte else 5000) * a, 1500, 11000, (.0002, .0010))
    return x + (.55 if not forte else .9) * bulles(rng, n, 260 if not forte else 1300, (.35, 2.4), 1.6)


def tonnerre(rng, k):
    """Éclair en zigzag : chaque tronçon du canal envoie une onde en N, qui arrive selon sa distance ; l'air mange l'aigu du lointain (Few, 1969)."""
    dist = [500, 1500, 3500, 900, 6000, 2400][k]
    n = n_(16)
    x = np.zeros(n)
    p, pts = np.array([0.0, dist, 0.0]), []
    d = np.array([0, 0, 1.0])
    for j in range(2600):                                           # marche : tronçons de 3 m, le canal monte à 5 km puis file à l'horizontale
        if j % 16 == 0:
            d = np.array([rng.normal(0, .8), rng.normal(0, .8), rng.uniform(.3, 1) if p[2] < 4500 else rng.normal(0, .3)])
            d /= np.linalg.norm(d)
        p = p + 3 * (d + rng.normal(0, .5, 3))
        pts.append(p.copy())
    P = np.array(pts)
    r = np.linalg.norm(P, axis=1)
    t = (r - r.min()) / 345
    for lo, hi in zip(*(lambda q: (q[:-1], q[1:]))(np.quantile(t, np.linspace(0, 1, 9)))):
        s = (t >= lo) & (t <= hi)
        y = np.zeros(n)
        i = n_(.05) + (t[s] * SR).astype(int)
        s2 = i < n - n_(.05)
        np.add.at(y, i[s2], rng.uniform(.3, 1, s2.sum()) * 500 / r[s][s2])
        dm = r[s].mean()
        L = n_(.007 + .000004 * dm)                                 # l'onde en N s'étire avec la distance
        N = np.linspace(1, -1, L) * env(L, .0004, .0004)
        x += filtre_g(signal.fftconvolve(y, N)[:n], lambda f: 10 ** (-absorbe(f, dm) / 20))
    return reverb(x, rng, 3.5, .5, .08, 700)[:n] * env(n, .002, 4)


def absorbe(f, d):
    from son_modeles import absorption
    return absorption(f) * d * 1.6


def drapeau(rng, k):
    """Toile qui bat : ondulations de 3 à 6 par seconde, claquement au bout du pli, drisse contre la hampe."""
    n = n_([17, 19][k])
    r = rafales(rng, n, .2, .16)
    x = .22 * bruit_g(rng, n, points((60, -6), (200, 0), (700, -4), (2500, -13), (8000, -26))) * r * (1 + .4 * gauche(rng, n, 6))
    t = 0.0
    while t < n / SR:
        i = n_(t) % n
        g = float(np.clip(r[i], 0, 1))
        m = n_(rng.uniform(.03, .07))
        y = bruit_g(rng, m, points((80, -4), (300, 0), (1200, -3), (4000, -12))) * decroit(m, rng.uniform(.005, .014), .0015)
        pose(x, y, i, g ** 1.6 * rng.uniform(.1, 1))
        if rng.random() < .10 * g:
            pose(x, modes([(1250, 1, .06), (2700, .5, .03), (4400, .3, .02)], .3, rng, .0003), i, .08)
        t += 1 / (2.5 + 4.5 * g) * rng.uniform(.6, 1.5)
    return x


# ------------------------------------------------------------------ machines de façade
def climatiseur(rng, k):
    """Climatiseur de fenêtre : ventilateur (raies de passage des pales), compresseur à 120 Hz un peu sous la vitesse de synchronisme, tôle qui vibre par moments."""
    n = n_([23, 29, 19][k])
    dur = n / SR
    t = temps(n)
    r = lambda f: round(f * dur) / dur
    pales = r([5 * 17.6, 4 * 14.2, 5 * 21.3][k])
    x = 1.0 * bruit_g(rng, n, points((40, -12), (120, -2), (350, 0), (900, -4), (2200, -11), (6000, -23), (12000, -36))) * (1 + .05 * gauche(rng, n, 3) + .05 * np.sin(TAU * r(pales / [5, 4, 5][k]) * t))
    for h, a in ((1, .30), (2, .16), (3, .07)):
        x += a * np.sin(TAU * r(pales * h) * t + .6 * lent(rng, n, 1.5) + rng.uniform(0, 6))
    comp = sum(a * np.sin(TAU * r(f) * t + rng.uniform(0, 6)) for f, a in ((58.3, .25), (60, .2), (116.6, .35), (120, .6), (174.9, .2), (240, .30), (360, .16), (480, .09), (600, .05)))
    x += comp * [.8, .45, 1.0][k] * (1 + .10 * gauche(rng, n, .5))
    vib = np.clip(gauche(rng, n, .25) - .5, 0, 1)                     # ferraille qui entre en vibration puis se tait
    tr = (np.sin(TAU * r(120) * t) > .985).astype(float)
    rp = np.zeros(n)
    pose(rp, modes([(740, 1, .004), (1480, .9, .003), (2650, .6, .002)], .03, rng, .0001), 0)
    x += .20 * [1, .2, 1.4][k] * vib * np.fft.irfft(np.fft.rfft(tr) * np.fft.rfft(rp), n)
    return x


def neon(rng, k=0):
    """Transformateur de néon : harmoniques pairs du secteur et grésillement des décharges, deux fois par période."""
    n = n_(11)
    t = temps(n)
    x = sum(a * np.sin(TAU * h * 60 * t + rng.uniform(0, 6)) for h, a in ((2, 1), (4, .55), (6, .5), (8, .28), (10, .25), (12, .12), (16, .10), (20, .05)))
    d = np.abs(np.sin(TAU * 60 * t))
    x += .35 * bruit(rng, n, 0, 2500, 9000) * d ** 8 * (.6 + .4 * lent(rng, n, 6))
    for _ in range(5):                                              # un faux contact
        m = n_(rng.uniform(.03, .15))
        pose(x, bande(rng.standard_normal(m), 1500, 9000) * d[:m] ** 10 * env(m, .002, .01), rng.integers(n), .7)
    return x


def ventilateur(rng, k=0):
    n = n_(17)
    t = temps(n)
    p = round(4.6 * 17) / 17
    ph = TAU * p * t + .3 * lent(rng, n, .4)
    x = bruit_g(rng, n, points((40, -4), (120, 0), (400, -6), (1500, -17), (6000, -32))) * (.7 + .3 * np.cos(ph) + .1 * np.cos(ph / 5))
    x += .08 * (np.sin(TAU * 120 * t) + .4 * np.sin(TAU * 240 * t))
    for j in range(int(17 * p / 5)):                                 # un tour : petit tic de la tige
        pose(x, modes([(1450, 1, .004), (2600, .5, .003), (420, .6, .008)], .05, rng, .0004), n_(j * 5 / p + rng.normal(0, .006)), .22 * rng.uniform(.4, 1))
    return x


# ------------------------------------------------------------------ cloches, fleuve, rails
def cloche(rng, f, duree=8.0, force=1.0, bat=.8):
    """Cloche d'église accordée à la tierce mineure : partiels de Rossing, doublets (bronze jamais rond), battant de fer ; aigus brefs, bourdon très long."""
    T = duree / 2.6 * (500 / f) ** .3
    p = []
    for r, a, ta in ((.5, .42, 1.6), (1, .36, .95), (1.183, .58, .72), (1.506, .26, .42), (2, 1.5, .46), (2.514, .5, .27), (2.662, .45, .25), (3.011, 1.0, .21), (4.166, .8, .12), (5.433, .55, .075),
                     (6.796, .32, .05), (8.215, .13, .035), (9.67, .08, .025), (11.2, .05, .018)):
        fr = f * r * (1 + (rng.normal(0, .004) if r > 2.2 else 0))
        p += [(fr, a, ta * T), (fr * (1 + rng.uniform(.2, .9) * bat / 440), a * rng.uniform(.10, .32), ta * T * .93)]
    x = modes(p, duree, rng, .00055 / force)
    return joint(x, impulsion(rng, .0008, .5))


def vole(rng, x, d=70):
    """Air chaud et vent entre le clocher et la rue : le niveau de chaque bande flotte."""
    y = np.zeros(len(x))
    for lo, hi, p in ((None, 500, .05), (500, 1500, .12), (1500, 4000, .22), (4000, None, .3)):
        y += filtre_fft(x, lo, hi, 4) * np.clip(1 + p * gauche(rng, len(x), 2.5), .2, 2)
    return au_loin(y, d)


def carillon(rng, suite, pas_s, duree_note, fin=7.0):
    n = n_(pas_s * len(suite) + fin)
    x = np.zeros(n)
    base = {}
    for i, f in enumerate(suite):
        if f:
            pose(x, cloche(np.random.default_rng(int(f * 10)), f, duree_note, rng.uniform(.75, 1.1)), n_(i * pas_s + rng.normal(0, .018)) if i else 0, rng.uniform(.75, 1.0), False)
    x = reverb(vole(rng, x), rng, 1.9, .35, .09, 3500)
    return x[:n] * env(n, .0005, fin * .5)


def corne(rng, k):
    """Corne à air de remorqueur, de navire, sirène à vapeur : membranes riches en harmoniques, pression qui s'établit, écho de l'autre rive."""
    d = [3.6, 2.4, 5.0][k]
    n = n_(d)
    t = temps(n)
    x = np.zeros(n)
    for f, g in (((155.6, 1), (196, .8), (233, .6)), ((220, 1), (277, .7)), ((87.3, 1), (110, .5)))[k]:
        p = np.minimum(1, t / rng.uniform(.10, .22)) * np.minimum(1, (d - t) / .25)
        ph = TAU * np.cumsum(f * (.965 + .035 * p) * (1 + .0015 * gauche(rng, n, 6))) / SR
        for h in range(1, int(5000 / f)):
            x += g * np.exp(-h * f / (500 + 1300 * p ** 2)) * np.sin(h * ph + .7 * h) * (h * f / (h * f + 220))
        x += .015 * bande(rng.standard_normal(n), 300, 2500) * p
        x *= 1
    x *= np.minimum(1, t / .12) * np.clip((d - t) / .3, 0, 1)
    return reverb(au_loin(x, 420), rng, 4.0, .75, .45, 1400)


def tramway(rng, k=0):
    """Gong au pied du wattman : deux coups."""
    x = np.zeros(n_(3))
    for t0, g in ((0, 1), (.36, .85), (1.02, .7)):
        p = [(f, a, ta) for f, a, ta in ((590, 1, .7), (592.5, .6, .6), (1405, .8, .35), (1411, .5, .3), (2390, .5, .2), (3510, .3, .12), (4800, .2, .07))]
        pose(x, joint(modes(p, 1.9, rng, .0004), impulsion(rng, .0005, .4)), n_(.002 + t0), g, False)
    return x * env(len(x), 0, .6)


def tramway_passage(rng, k):
    """Tramway ancien de la berge : grondement, joints de rails par paires de roues, moteurs en gémissement, crissement léger."""
    d = 12
    n = n_(d)
    t = temps(n)
    v = np.interp(t, [0, 5, 12], [5.5, 6.5, 6.0])
    s = np.cumsum(v) / SR
    x = .8 * bruit_g(rng, n, points((25, -6), (60, 0), (150, -2), (450, -7), (1200, -13), (4000, -26))) * (1 + .15 * gauche(rng, n, 6))
    for q in np.arange(0, s[-1], 12.0):                             # un joint tous les 12 m, quatre essieux
        for e in (0, 1.6, 7.2, 8.8):
            i = np.searchsorted(s, q + e)
            if i < n:
                pose(x, joint(modes([(62, 1.3, .05), (105, 1, .04), (190, .7, .025), (640, .5, .02), (1320, .35, .015), (2350, .2, .01)], .3, rng, .0012), impulsion(rng, .001, .25)), i, 3.0 * rng.uniform(.6, 1), False)
    ph = TAU * np.cumsum(v * 62) / SR
    x += .10 * (np.sin(ph) + .6 * np.sin(2 * ph) + .3 * np.sin(3 * ph))
    c = np.clip(gauche(rng, n, .5) - .8, 0, 1.2)
    f = 2350 * (1 + .004 * gauche(rng, n, 12))
    x += .16 * c * (np.sin(TAU * np.cumsum(f) / SR) + .5 * np.sin(TAU * np.cumsum(f * 2.31) / SR)) * (.6 + .4 * lent(rng, n, 40))
    y0, px = 9.0, (s - s[-1] / 2)
    dist = np.sqrt(px ** 2 + y0 ** 2)
    return x * y0 / dist * env(n, 1.0, 1.5)


def carillon_vent(rng, k):
    """Tubes d'aluminium suspendus : barres libres, gamme pentatonique, frappe molle du disque de bois."""
    x = np.zeros(n_(5.5))
    base = [587.3, 523.3, 659.3][k]
    notes = [base * 2 ** (d / 12) for d in (0, 2, 4, 7, 9)]
    t = .02
    while t < 2.9:
        f = notes[rng.integers(5)]
        p = []
        for r, a, ta in ((1, 1, 1.5), (2.756, .45, .7), (5.404, .16, .3), (8.93, .05, .12)):
            p += [(f * r, a, ta), (f * r * 1.0016, a * .5, ta * .9)]
        pose(x, joint(modes(p, 2.5, rng, .0011), .3 * table(rng)), n_(t), rng.uniform(.15, 1) ** 1.3, False)
        t += rng.gamma(1.6, .28)
    return x * env(len(x), 0, 1.5)


def carnet(rng, k):
    n = n_(.9)
    x = np.zeros(n)
    t = temps(n)
    if k < 2:                                                       # la page se plie (craquements du papier) puis retombe
        e = np.interp(t, [0, .08, .3, .5, .6, .75], [0, .5, 1, .35, .8, 0])
        x = grains(rng, n, 2600 * e, 1200, 9000, (.0003, .0016)) * .3 + .10 * bruit_g(rng, n, points((300, -20), (1200, -5), (4000, 0), (9000, -8))) * e * (.4 + .6 * lent(rng, n, 30))
        pose(x, modes([(180, 1, .012), (420, .7, .008), (900, .4, .005)], .1, rng, .004), n_(.6), .5, False)
    else:                                                           # traits de crayon : grain du papier, la planchette résonne à peine
        q = .03
        for j in range(5):
            d = rng.uniform(.05, .14)
            m = n_(d)
            u = np.linspace(0, 1, m)
            v = np.sin(np.pi * u) ** .6
            y = bruit_g(rng, m, points((300, -14), (900, -5), (3000, 0), (6500, -3), (12000, -16))) * v * (.5 + .5 * lent(rng, m, 70))
            pose(x, y, n_(q), rng.uniform(.6, 1), False)
            q += d + rng.uniform(.02, .08)
    return x


def trousseau(rng, k):
    """Clés de fer : quelques clés, toujours les mêmes, qui s'entrechoquent en cascade."""
    r = np.random.default_rng(5)
    cles = [[(f, 1, .05), (f * 2.1, .7, .035), (f * 3.4, .5, .02), (f * 5.1, .25, .012)] for f in r.uniform(1300, 3200, 6)]
    x, t = np.zeros(n_(1.4)), .01
    for _ in range(26):
        for c in rng.choice(6, 2, replace=False):
            pose(x, modes([(f * rng.uniform(.995, 1.005), a * rng.uniform(.4, 1), ta) for f, a, ta in cles[c]], .3, rng, .00012), n_(t), rng.uniform(.1, 1) ** 1.5, False)
        t += rng.exponential(.022) + (.18 if rng.random() < .08 else 0)
        if t > 1:
            break
    return x


def sirene(rng, k):
    """Sirène américaine (« wail » 0,5 à 1,4 kHz) à un kilomètre, qui s'éloigne derrière les toits."""
    n = n_([19, 15][k])
    t = temps(n)
    per = [4.2, 3.1][k]
    u = (t / per) % 1
    f = 520 + 830 * np.where(u < .38, (u / .38) ** .7, (1 - (u - .38) / .62) ** 1.4)
    ph = TAU * np.cumsum(f * np.interp(t, [0, n / SR], [1.02, .97])) / SR
    x = sum(np.sin(h * ph) / h for h in (1, 2, 3, 5))
    x = vole(rng, x, 500) * np.sin(np.pi * t / t[-1]) ** 1.2
    return reverb(x, rng, 3.0, 1.0, .2, 1300)


def applaudissements(rng, k):
    """Mains : cavité entre les paumes (600 à 1 800 Hz), chacun son tempo ; quelques sifflets et « wou »."""
    n = n_([5.5, 4.2][k])
    x = np.zeros(n + n_(.8))
    for _ in range([16, 9][k]):
        f, per, t, fin, g, d = rng.uniform(620, 1700), rng.uniform(.21, .33), rng.uniform(0, .6), rng.uniform(.5, 1) * n / SR, rng.uniform(.25, 1), rng.uniform(2.5, 7)
        while t < fin:
            y = modes([(f * rng.uniform(.94, 1.06), 1, .0035), (f * 2.1 * rng.uniform(.95, 1.05), .6, .002), (f * 3.6, .35, .0013)], .03, rng, .00025)
            pose(x, joint(y, impulsion(rng, .0005, .5)), n_(t), g * rng.uniform(.6, 1.1) * min(1, (fin - t) * 1.2), False)
            t += per * rng.uniform(.93, 1.07)
    for _ in range(2 - k):
        v = Voix(rng, None, .8)
        pose(x, v.cri(rng), n_(rng.uniform(.2, 1.6)), .055, False)
    return reverb(passe_haut(x, 450), rng, .5, .15, .012, 5000)
