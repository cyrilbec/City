"""Modèles acoustiques de tools/synthese_sons.py : outils, propagation, voix, chocs, eau, musique. Python, numpy et scipy ; aucun enregistrement.

Unité : le pascal. Une source rendue par `cale(x, L)` a un niveau de L dB(A) à 1 m ; `Scene` la place à sa distance
(1/d, absorption de l'air ISO 9613-1, deux micros écartés) et ajoute le champ réverbéré du lieu : les plans se dosent d'eux-mêmes.
"""
import math

import numpy as np
from scipy import signal

SR = 48000
TAU = 2 * math.pi
C_SON = 347.0                    # m/s à 27 °C


def n_(s):
    return int(round(s * SR))


def temps(n, fs=SR):
    return np.arange(n) / fs


def db(v):
    return 10 ** (v / 20)


# ------------------------------------------------------------------ outils
def filtre_g(x, gain):
    """Filtre sans phase, circulaire ; `gain` : fonction des fréquences."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(np.fft.rfft(x) * gain(f), len(x))


def g_bande(f_bas=None, f_haut=None, pente=2):
    def g(f):
        r = np.ones_like(f)
        if f_bas:
            r *= (f / f_bas) ** pente / np.sqrt(1 + (f / f_bas) ** (2 * pente))
        if f_haut:
            r /= np.sqrt(1 + (f / f_haut) ** (2 * pente))
        return r
    return g


def filtre_fft(x, f_bas=None, f_haut=None, pente=2):
    return filtre_g(x, g_bande(f_bas, f_haut, pente))


def points(*pts):
    """Gain donné par des points (Hz, dB), interpolé en log-fréquence."""
    lf, g = np.log([p[0] for p in pts]), [p[1] for p in pts]
    return lambda f: 10 ** (np.interp(np.log(np.maximum(f, 1)), lf, g) / 20)


def bruit(rng, n, couleur=0.0, f_bas=20, f_haut=None):
    """Bruit de spectre d'amplitude en f^-couleur (0 blanc, 0,5 rose, 1 brun), efficace 1, circulaire."""
    f = np.fft.rfftfreq(n, 1 / SR)
    g = np.zeros_like(f)
    g[1:] = f[1:] ** -couleur
    g *= g_bande(f_bas, f_haut)(f)
    x = np.fft.irfft(g * (rng.standard_normal(len(f)) + 1j * rng.standard_normal(len(f))), n)
    return x / (np.std(x) + 1e-12)


def bruit_g(rng, n, gain):
    x = filtre_g(rng.standard_normal(n), gain)
    return x / (np.std(x) + 1e-12)


def lent(rng, n, f_max, lo=0.0, hi=1.0):
    """Courbe lente aléatoire (périodique) entre lo et hi, variations jusqu'à f_max Hz."""
    k = max(int(n / SR * f_max), 1)
    m = max(k * 16, 64)
    X = np.zeros(m // 2 + 1, complex)
    X[1:k + 1] = rng.standard_normal(k) + 1j * rng.standard_normal(k)
    c = np.fft.irfft(X, m)
    c = (c - c.min()) / (c.max() - c.min() + 1e-12)
    return lo + (hi - lo) * np.interp(np.arange(n) * m / n, np.arange(m + 1), np.append(c, c[0]))


def gauche(rng, n, f_max):
    """Courbe lente gaussienne centrée, écart type 1."""
    x = lent(rng, n, f_max)
    return (x - x.mean()) / (x.std() + 1e-12)


def pose(buf, x, i, g=1.0, boucle=True):
    """Ajoute x à partir de l'échantillon i ; en boucle, ce qui dépasse revient au début."""
    n = len(buf)
    i = int(i)
    if not boucle:
        if i < 0:
            x, i = x[-i:], 0
        if i < n:
            m = min(len(x), n - i)
            buf[i:i + m] += g * x[:m]
        return
    i %= n
    while len(x):
        m = min(len(x), n - i)
        buf[i:i + m] += g * x[:m]
        x, i = x[m:], 0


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
    e[:a] *= .5 - .5 * np.cos(np.pi * np.arange(a) / max(a, 1))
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


def allonge(x, s):
    return np.concatenate((x, np.zeros(n_(s))))


def joint(*xs):
    """Somme de signaux de longueurs différentes."""
    r = np.zeros(max(len(x) for x in xs))
    for x in xs:
        r[:len(x)] += x
    return r


# ------------------------------------------------------------------ niveaux
def g_a(f):
    f2 = np.maximum(f, 1.0) ** 2
    return 1.2589 * 12194 ** 2 * f2 ** 2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2))


def niveau_a(x, fenetre=None):
    """dB(A) d'un signal en pascals : moyenne, ou la plus forte `fenetre` (s)."""
    if x.ndim > 1:
        return 10 * math.log10(np.mean([10 ** (niveau_a(x[:, c], fenetre) / 10) for c in range(x.shape[1])]))
    y = filtre_g(x, g_a) ** 2
    if fenetre and len(y) > n_(fenetre):
        c = np.concatenate(([0], np.cumsum(y)))
        w = n_(fenetre)
        p = (c[w:] - c[:-w]).max() / w
    else:
        p = y.mean()
    return 10 * math.log10(p / 4e-10 + 1e-12)


def cale(x, L, fenetre=.125):
    """Met x en pascals : sa plus forte tranche de 125 ms (constante « rapide » du sonomètre) à L dB(A) à 1 m."""
    return x * db(L - niveau_a(x, fenetre))


def cale_moy(x, L):
    return x * db(L - niveau_a(x))


def sonie(x, court=False):
    """Sonie façon UIT-R BS.1770 (pondération K) : moyenne d'une boucle, plus forte tranche de 400 ms d'un son bref."""
    y = x if x.ndim > 1 else x[:, None]
    y = signal.lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], y, axis=0)
    y = signal.lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], y, axis=0) ** 2
    p = y.mean(axis=1)                                              # moyenne des canaux : un fond stéréo et une source mono se comparent
    if court:
        w = n_(.4)
        c = np.concatenate(([0], np.cumsum(np.concatenate((p, np.zeros(max(w - len(p), 1)))))))
        m = (c[w:] - c[:-w]).max() / w
    else:
        m = p.mean()
    return -.691 + 10 * math.log10(m + 1e-14)


# ------------------------------------------------------------------ propagation
def absorption(f, T=28.0, hr=75.0):
    """Absorption de l'air en dB/m (ISO 9613-1, pression normale)."""
    f = np.asarray(f, float)
    T0, Tk = 293.15, T + 273.15
    h = hr * 10 ** (-6.8346 * (273.16 / Tk) ** 1.261 + 4.6151)
    fo = 24 + 4.04e4 * h * (.02 + h) / (.391 + h)
    fn = (Tk / T0) ** -.5 * (9 + 280 * h * math.exp(-4.170 * ((Tk / T0) ** (-1 / 3) - 1)))
    return 8.686 * f ** 2 * (1.84e-11 * (Tk / T0) ** .5 + (Tk / T0) ** -2.5 * (
        .01275 * math.exp(-2239.1 / Tk) / (fo + f ** 2 / fo) + .1068 * math.exp(-3352 / Tk) / (fn + f ** 2 / fn)))


def au_loin(x, d, f_haut=None):
    """Aigus perdus sur d mètres, et masque éventuel (derrière un îlot)."""
    if d < 8 and not f_haut:
        return x
    g = g_bande(None, f_haut, 1)
    return filtre_g(x, lambda f: 10 ** (-absorption(f) * d / 20) * g(f))


def reponse(rng, rt, premiers=((.012, .5), (.023, .4), (.037, .3)), f_haut=6000, diffus=.004):
    """Réponse réverbérée stéréo d'énergie 1 : premiers échos (façades), queue diffuse dont les aigus meurent plus vite.
    Les deux canaux se ressemblent dans le grave et sont indépendants dans l'aigu, comme deux micros à 17 cm en champ diffus."""
    n = n_(rt * 1.15 + .06)
    t = temps(n)
    def queue():
        q = np.zeros(n)
        for lo, hi, k in ((60, 400, 1.05), (400, 1600, 1.0), (1600, 5000, .72), (5000, 12000, .4)):
            q += bande(rng.standard_normal(n), lo, hi) * np.exp(-6.9 * t / (rt * k)) * (1 if hi < f_haut * 1.5 else .5)
        return q * (1 - np.exp(-t / max(diffus, 1e-4)))
    A, B = queue(), queue()
    f = np.fft.rfftfreq(n, 1 / SR)
    c = np.abs(np.sinc(2 * f * .17 / C_SON))
    R = np.fft.irfft(np.fft.rfft(A) * c + np.fft.rfft(B) * np.sqrt(1 - c ** 2), n)
    ri = np.stack([A, R], axis=1)
    e = np.sqrt((ri ** 2).sum(axis=0).mean())
    for i, (s, g) in enumerate(premiers):
        for ch in range(2):
            k = n_(s * rng.uniform(.93, 1.07))
            m = n_(.003)
            if k + m < n:
                ri[k:k + m, ch] += rng.standard_normal(m) * np.exp(-np.arange(m) / m * 4) * g * e / math.sqrt(m) * 1.8 * (1 if (i + ch) % 2 else .6)
    return ri / np.sqrt((ri ** 2).sum(axis=0).mean())


LIEUX = {  # rt60 (s), champ réverbéré relatif au direct à 1 m (d'après 4/A), distance où il s'épuise (m), premiers échos (s, gain)
    "rue": (1.0, .24, 45, ((.016, .7), (.031, .5), (.052, .35))), "rue_large": (1.1, .13, 60, ((.035, .6), (.07, .4))),
    "place": (1.3, .05, 120, ((.12, .5), (.19, .35))), "cour": (.8, .5, 200, ((.014, .7), (.027, .55), (.041, .4))),
    "berge": (.6, .015, 200, ((.02, .2),)), "nef": (5.0, .4, 900, ((.045, .5), (.09, .4))), "salle": (.6, .55, 200, ((.008, .6), (.014, .5), (.021, .4)))}


def oreilles(az):
    """Gains et retards (s) des deux micros pour un azimut en radians (0 devant, positif à droite)."""
    ouvert = math.radians(55)
    g = .68 + .32 * np.cos(az + ouvert), .68 + .32 * np.cos(az - ouvert)
    r = .085 / C_SON * np.sin(az)
    return g, (r, -r)


class Scene:
    """Prise de son stéréo bouclée : direct placé, champ réverbéré commun, plus un fond diffus."""

    def __init__(self, n, rng, lieu, rev=None):
        self.n, self.rng = n, rng
        self.rt, self.g, self.dc, self.echos = LIEUX[lieu]
        if rev is not None:
            self.g = rev
        self.direct, self.envoi, self.diffus = np.zeros((n, 2)), np.zeros(n), np.zeros((n, 2))

    def pose(self, x, i, az, d, g=1.0, f_haut=None, envoi=1.0):
        x = au_loin(x, d, f_haut) * g
        (gl, gr), (rl, rr) = oreilles(az)
        base = n_(d / C_SON) % self.n if d < 340 else 0
        for ch, (gg, r) in enumerate(((gl, rl), (gr, rr))):
            pose(self.direct[:, ch], x, i + base + int(round((r + .0003) * SR)), gg / max(d, .7))
        pose(self.envoi, x, i, self.g * envoi / (1 + d / self.dc) * min(1, 25 / d))        # source hors du lieu : elle y entre déjà affaiblie

    def passe(self, x, i, x0, vx, y0, g=1.0, f_haut=None, envoi=1.0, pente=0.0):
        """Source qui défile à vx m/s sur une ligne à y0 m (devant si y0 > 0) : distance, azimut, effet Doppler."""
        t = temps(len(x))
        px, py = x0 + vx * t, y0 + pente * t
        d = np.sqrt(px ** 2 + py ** 2 + .5)
        az = np.arctan2(px, py)
        (gl, gr), (rl, rr) = oreilles(az)
        d0 = d.min()
        x = au_loin(x, float(np.median(d)) if f_haut or np.median(d) > 15 else 0, f_haut) * g
        for ch, (gg, r) in enumerate(((gl, rl), (gr, rr))):
            y = np.interp(t - (d - d0) / C_SON - r, t, x, 0, 0) * gg / np.maximum(d, .7)
            pose(self.direct[:, ch], y, i)
        pose(self.envoi, x / (1 + d / self.dc) * np.minimum(1, 25 / d), i, self.g * envoi)

    def fond(self, f):
        """Champ diffus : f(rng) donne un canal ; grave commun, aigu indépendant."""
        a, b = f(self.rng), f(self.rng)
        fr = np.fft.rfftfreq(self.n, 1 / SR)
        c = np.abs(np.sinc(2 * fr * .17 / C_SON))
        A, B = np.fft.rfft(a), np.fft.rfft(b)
        self.diffus += np.stack([a, np.fft.irfft(A * c + B * np.sqrt(1 - c ** 2), self.n)], axis=1)

    def rendu(self, direct=True):
        ri = reponse(self.rng, self.rt, self.echos)
        E = np.fft.rfft(self.envoi)
        y = self.diffus.copy()
        if direct:
            y += self.direct
        for ch in range(2):
            r = np.zeros(self.n)
            pose(r, ri[:, ch], 0)
            y[:, ch] += np.fft.irfft(E * np.fft.rfft(r), self.n)
        return y


def reverb(x, rng, duree, mouille=.15, pre=0.01, f_haut=5000, boucle=False):
    """Un peu de lieu autour d'une source mono (le moteur ajoute la réverbération du lieu où l'on est)."""
    ri = reponse(rng, duree, ((pre + .004, .5), (pre + .011, .35)), f_haut)[:, 0]
    if boucle:
        r = np.zeros(len(x))
        pose(r, ri, 0)
        return x + mouille * np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(r), len(x))
    y = signal.fftconvolve(x, ri) * mouille
    y[:len(x)] += x
    return y


# ------------------------------------------------------------------ modes et chocs
def modes(liste, duree, rng, dur_choc=.0004, phase=False):
    """Réponse d'un solide à un choc : modes (fréquence, amplitude, tau) frappés par une impulsion de Hertz (demi-sinus de `dur_choc` s :
    plus elle est longue, plus le choc est mou et l'aigu absent)."""
    n = n_(duree)
    t = temps(n)
    x = np.zeros(n)
    for f, a, tau in liste:
        if 15 < f < SR / 2 - 1500:
            hertz = (1 + (f * dur_choc / .75) ** 2) ** -1.1         # enveloppe du spectre d'un demi-sinus, sans ses zéros (le contact réel n'est jamais si régulier)
            m = min(n, n_(tau * 8))
            x[:m] += a * hertz * np.exp(-t[:m] / tau) * np.sin(TAU * f * t[:m] + (rng.uniform(0, TAU) if phase else 0))
    k = min(n_(max(dur_choc, .0003)), n)
    x[:k] *= np.sin(np.pi / 2 * np.arange(k) / k)
    return x * env(n, 0, min(.02, duree / 4))


def impulsion(rng, duree_choc, bruit_=.5):
    """Bruit de contact : une courte bouffée dont la largeur de bande suit la durée du choc."""
    n = n_(duree_choc * 6 + .002)
    x = passe_bas(rng.standard_normal(n), min(1.2 / duree_choc, 15000), 1) * decroit(n, duree_choc, duree_choc / 3)
    x = passe_haut(x, 250, 1)
    return x / (np.abs(x).max() + 1e-9) * bruit_


def grains(rng, n, densite, lo, hi, tau=(.0006, .003)):
    """Frottement et graviers : micro-chocs de Poisson (densité par seconde, fonction du temps), chacun un mode très amorti (méthode PhISEM)."""
    x = np.zeros(n)
    dens = np.broadcast_to(densite, (n,))
    c = np.concatenate(([0], np.cumsum(dens))) / SR
    nb = rng.poisson(c[-1])
    if not nb:
        return x
    for i, f, ta, g in zip(np.searchsorted(c, rng.uniform(0, c[-1], nb)), np.exp(rng.uniform(math.log(lo), math.log(hi), nb)),
                           np.exp(rng.uniform(math.log(tau[0]), math.log(tau[1]), nb)), rng.pareto(2.2, nb).clip(0, 8) + .1):
        m = n_(ta * 6)
        t = temps(m)
        pose(x, g * np.exp(-t / ta) * np.sin(TAU * f * t), i, 1.0, False)
    return x


def verre(rng, genre="verre", choc=.00035):
    """Verre à pied, gobelet, assiette, couvert : rapports de modes mesurés sur les objets (verre : n^2 ; barre libre : 1 - 2,76 - 5,40 - 8,93), doublets."""
    if genre == "verre":
        f, r, tau = rng.uniform(900, 1900), (1, 2.32, 4.25, 6.63, 9.38), rng.uniform(.10, .45)
    elif genre == "glacon":
        f, r, tau = rng.uniform(2300, 3800), (1, 1.52, 2.32, 3.1, 4.25), rng.uniform(.02, .05)
    elif genre == "bouteille":
        f, r, tau = rng.uniform(1700, 2600), (1, 1.46, 2.12, 2.9, 3.7), rng.uniform(.03, .08)
    elif genre == "assiette":
        f, r, tau = rng.uniform(850, 1700), (1, 1.62, 2.41, 3.33, 4.4, 5.7), rng.uniform(.03, .09)
    elif genre == "casserole":
        f, r, tau = rng.uniform(320, 700), (1, 1.68, 2.52, 3.61, 4.8, 6.3, 7.9), rng.uniform(.10, .3)
    else:
        f, r, tau = rng.uniform(1100, 2300), (1, 2.756, 5.404, 8.933), rng.uniform(.05, .16)
    p = []
    for k, q in enumerate(r):
        a = rng.uniform(.4, 1) / (1 + .55 * k)
        ta = tau / (1 + .8 * k)
        fk = f * q * rng.uniform(.985, 1.015)
        p += [(fk, a, ta), (fk * rng.uniform(1.001, 1.006), a * .7, ta * .9)]
    x = modes(p, min(tau * 7 + .02, 1.6), rng, choc * rng.uniform(.6, 1.6))
    c = impulsion(rng, choc, .4)
    x = joint(x / (np.abs(x).max() + 1e-9), c)
    return x


def table(rng, bois=True):
    """La table sous l'objet : coup sourd et bref."""
    if bois:
        p = [(rng.uniform(140, 210), 1, .022), (rng.uniform(260, 380), .7, .016), (rng.uniform(480, 800), .45, .010), (rng.uniform(900, 1500), .25, .006)]
    else:
        p = [(rng.uniform(260, 420) * k, 1 / k, .06 / k) for k in (1, 1.6, 2.4, 3.5, 5.1)]
    x = modes(p, .3, rng, .0009)
    return x / np.abs(x).max()


# ------------------------------------------------------------------ eau
def bulle(rng, r, monte=0.0):
    """Bulle de rayon r (m) : fréquence de Minnaert 3,26/r, amortissement et montée d'après van den Doel (2005)."""
    f = 3.26 / r
    am = .13 / r + .0072 * r ** -1.5
    m = min(n_(5 / am), n_(.25))
    t = temps(m)
    x = np.sin(TAU * f * (t + .5 * monte * am * t * t)) * np.exp(-am * t)
    k = min(n_(.0004), m)
    x[:k] *= np.linspace(0, 1, k)
    return x


def bulles(rng, n, par_s, r_mm=(.4, 4.0), pente=1.3, densite=None, monte=.1):
    """Pluie de bulles ; beaucoup de petites, peu de grosses. Taux par seconde, modulable par `densite` (0..1)."""
    x = np.zeros(n)
    nb = rng.poisson(par_s * n / SR)
    pos = rng.integers(0, n, nb)
    u = rng.uniform(size=nb)
    a, b = r_mm[0] ** -pente, r_mm[1] ** -pente
    r = (a + u * (b - a)) ** (-1 / pente)
    garde = np.ones(nb, bool) if densite is None else rng.uniform(size=nb) < densite[pos]
    for i, rr in zip(pos[garde], r[garde]):
        pose(x, bulle(rng, rr * 1e-3, rng.uniform(0, monte)), i, (rr / 2) ** 1.1 * rng.uniform(.05, 1) ** 1.6)
    return x


# ------------------------------------------------------------------ voix : glotte, conduit vocal à formants mobiles, consonnes, prosodie
FV = 24000
# voyelles américaines (Peterson et Barney 1952, hommes : F1, F2, F3) ; les diphtongues vont de l'une à l'autre
VOYELLES = {"i": (270, 2290, 3010), "I": (390, 1990, 2550), "e": (530, 1840, 2480), "ae": (660, 1720, 2410), "a": (730, 1090, 2440), "o": (570, 840, 2410),
            "U": (440, 1020, 2240), "u": (300, 870, 2240), "^": (640, 1190, 2390), "er": (490, 1350, 1690), "@": (500, 1450, 2450)}
NOYAUX = [("i",), ("I",), ("I",), ("e",), ("ae",), ("a",), ("o",), ("U",), ("u",), ("^",), ("^",), ("er",), ("@",), ("@",), ("@",), ("a", "I"), ("e", "i"), ("o", "U"), ("a", "U"), ("^", "i")]
# consonnes : formants visés, voisement, souffle filtré par le conduit, friction et son spectre (centre, largeur en Hz), durée, occlusion
CONS = {"m": ((250, 1100, 2300), .55, 0, 0, None, .070, False), "n": ((250, 1500, 2500), .55, 0, 0, None, .060, False), "l": ((360, 1150, 2700), .75, 0, 0, None, .060, False),
        "r": ((350, 1150, 1600), .75, 0, 0, None, .065, False), "w": ((300, 650, 2200), .7, 0, 0, None, .065, False), "j": ((280, 2200, 2950), .7, 0, 0, None, .055, False),
        "h": (None, .1, .55, 0, None, .060, False), "s": ((320, 1500, 2600), 0, 0, .55, (6800, 2200), .100, False), "z": ((300, 1500, 2600), .35, 0, .30, (6500, 2200), .075, False),
        "S": ((320, 1700, 2400), 0, 0, .55, (3400, 1300), .105, False), "f": ((330, 1000, 2200), 0, 0, .13, (7000, 5000), .090, False), "D": ((300, 1300, 2500), .5, 0, .06, (6000, 4500), .045, False),
        "v": ((300, 1000, 2200), .5, 0, .07, (6500, 5000), .055, False),
        "p": ((300, 800, 2200), 0, .35, .25, (900, 1100), .085, True), "t": ((320, 1700, 2600), 0, .3, .50, (4500, 2300), .080, True), "k": ((320, 1850, 2350), 0, .35, .40, (2100, 900), .090, True),
        "b": ((250, 800, 2200), .25, 0, .12, (800, 900), .060, True), "d": ((250, 1700, 2600), .25, 0, .22, (4000, 2000), .055, True), "g": ((250, 1800, 2350), .25, 0, .18, (2000, 900), .060, True)}
ATTAQUES = "t t d D D s s n m l r w w h h k b b p f g j S".split()
FINALES = "n n t t d s z z l r k m v".split()


class Voix:
    """Une personne : hauteur, longueur du conduit, débit, effort (0 confidence, 1 cri), souffle, éraillement."""

    def __init__(self, rng, sexe=None, effort=.35):
        self.sexe = s = sexe or rng.choice(["F", "M", "M", "F", "E"], p=[.24, .26, .24, .21, .05])
        self.f0 = {"F": 200, "M": 115, "E": 285}[s] * math.exp(rng.normal(0, .13)) * (1 + .55 * max(effort - .3, 0))     # l'effort monte la voix (effet Lombard)
        self.k = {"F": 1.17, "M": 1.0, "E": 1.36}[s] * rng.uniform(.95, 1.05)
        self.debit = rng.uniform(4.2, 6.3)
        self.effort = effort
        self.souffle = rng.uniform(.02, .10) * (1.4 if s == "F" else 1)
        self.gigue = rng.uniform(.004, .012)
        self.eraille = rng.random() < .25
        oq = np.clip(.66 - .28 * effort + rng.normal(0, .04), .35, .8)
        # onde de débit dérivée (KLGLOTT88), harmoniques sous 11 kHz : pas de repliement
        t = np.arange(4096) / 4096
        g = np.where(t < oq, 2 * t / oq - 3 * (t / oq) ** 2, 0)
        G = np.fft.rfft(g)
        h = np.arange(len(G))
        self.G, self.ftilt = np.fft.rfft(g), 1800 + 6000 * effort * rng.uniform(.8, 1.25)
        self.bosses = [(3500 * self.k ** .5, 250), (4300 * self.k ** .5, 350), (5400 * self.k ** .5, 600), (7000, 1200)]

    def rend(self, rng, F, av, ah, af, fric, f0):
        """Commandes toutes les 5 ms -> signal à 48 kHz. Filtre = réponse du conduit recalculée à chaque trame."""
        hop, N, nf = 120, 480, 1024
        T = len(f0)
        n = T * hop
        i = np.arange(n) / hop
        r = np.arange(T)
        jit = np.convolve(rng.standard_normal(T + 4), np.ones(5) / 5, "valid") * self.gigue * 2.2
        f = np.interp(i, r, f0 * (1 + jit))
        ph = np.cumsum(f) / FV + rng.uniform()
        h = np.arange(len(self.G))
        fm = float(np.max(f0)) * 1.02
        G = self.G * (h * fm < 11500) / np.sqrt(1 + (h * fm / self.ftilt) ** 2)
        G[0] = 0
        onde = np.fft.irfft(G, 4096)
        src = np.interp(ph % 1, np.linspace(0, 1, 4097), np.append(onde, onde[0]) / onde.std())
        cyc = np.floor(ph).astype(int)
        cyc -= cyc[0]
        shim = 1 + rng.standard_normal(cyc[-1] + 2) * (.16 if self.eraille else .06)
        src *= shim[cyc]
        ouvre = .35 + .65 * (.5 - .5 * np.cos(TAU * (ph % 1)))      # le souffle sort quand la glotte est ouverte
        w = rng.standard_normal(n + 1)
        w = .7 * (w[1:] - .9 * w[:-1])                              # souffle : rien dans le grave
        voise = src * np.interp(i, r, av) + w * (np.interp(i, r, av) * self.souffle * ouvre * 2 + np.interp(i, r, ah) * .5)
        bf = rng.standard_normal(n) * np.interp(i, r, af)
        fr = np.fft.rfftfreq(nf, 1 / FV)
        s = 1j * fr
        H = np.tile(((1 + (fr / 900) ** 2) ** (.2 + .25 * self.effort) * (1 + (fr / 4300) ** 4) ** .4).astype(np.complex64), (T, 1))        # calé sur le spectre moyen de la parole (Byrne 1994)
        for k in range(3):
            Fk = (F[:, k] * self.k)[:, None]
            B = (60 + 25 * k + .04 * Fk) * (1 + .5 * (av < .2)[:, None])
            H *= (Fk ** 2 / (Fk ** 2 - fr ** 2 + s * B)).astype(np.complex64)
        for Fk, B in self.bosses:
            H *= (Fk ** 2 / (Fk ** 2 - fr ** 2 + s * B)).astype(np.complex64)
        c, l = fric[:, :1], fric[:, 1:]
        HF = np.exp(-.5 * ((fr - c) / l) ** 2) + .03
        fen = np.hanning(N + 1)[:N]
        def trames(x):
            x = np.concatenate((np.zeros(N // 2), x, np.zeros(N)))
            return np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, N)[::hop][:T] * fen, nf)
        Y = np.fft.irfft(trames(voise) * H + trames(bf) * HF * 2.2, nf)
        y = np.zeros(n + nf + N)
        for k in range(math.ceil(nf / hop)):                        # recouvrement par colonnes : pas de boucle sur les trames
            m = Y[:, k * hop:(k + 1) * hop]
            seg = np.zeros(T * hop)
            seg.reshape(T, hop)[:, :m.shape[1]] = m
            y[k * hop:k * hop + n] += seg
        y = y[N // 2:n + N // 2]
        return signal.resample_poly(y, 2, 1)

    def phrase(self, rng, duree, question=None):
        """Suite de syllabes à l'anglaise (accent, réduction, voyelle finale allongée) sur une phrase d'intonation ; aucun mot voulu."""
        seg = []                                                    # (durée, F, av, ah, af, fric)
        accents = []
        t = 0.0
        question = rng.random() < .22 if question is None else question
        k = 0
        prec = (500, 1450, 2450)
        while t < duree:
            fort = k % 2 == rng.integers(2) or rng.random() < .25
            d_syl = rng.gamma(9, 1 / 9) / self.debit * (1.18 if fort else .72)
            fin = t + d_syl * 1.4 >= duree
            if fin:
                d_syl *= 1.55
            noy = NOYAUX[rng.integers(len(NOYAUX))] if fort or rng.random() < .3 else ("@",)
            att = [ATTAQUES[rng.integers(len(ATTAQUES))]] if rng.random() < .82 else []
            if att and att[0] in "ptkbdg" and rng.random() < .22:
                att.append("lrw"[rng.integers(3)])
            elif att == ["s"] and rng.random() < .35:
                att.append("tkpnlw"[rng.integers(6)])
            coda = [FINALES[rng.integers(len(FINALES))]] if rng.random() < .45 else []
            dc = 0
            for groupe_, vers in ((att, noy[0]), (None, None), (coda, noy[-1])):
                if groupe_ is None:
                    dv = max(d_syl - dc, .045)
                    amp = (1.0 if fort else .62) * rng.uniform(.85, 1.1)
                    for q, v in enumerate(noy):
                        Fv = np.array(VOYELLES[v], float)
                        if not fort:
                            Fv = .6 * Fv + .4 * np.array((500, 1450, 2450))        # voyelle réduite
                        seg.append((dv / len(noy), Fv * rng.uniform(.96, 1.04, 3), amp, .015, 0, None))
                        prec = Fv
                    if fort:
                        accents.append((t + dc + dv * .35, rng.uniform(.7, 1.5)))
                    dc += dv
                    continue
                for c in groupe_:
                    F, av, ah, af, fric, d, occ = CONS[c]
                    F = np.array(VOYELLES[vers] if F is None else F, float)
                    d *= rng.uniform(.75, 1.25) * 5.2 / self.debit
                    if occ:
                        seg.append((d * .62, F, av * .5, 0, 0, fric))
                        seg.append((.010, F, av, 0, af * rng.uniform(.7, 1.3), fric))
                        if ah:
                            seg.append((.028 * rng.uniform(.6, 1.4), .5 * F + .5 * np.array(VOYELLES[vers]), 0, ah, 0, fric))
                    else:
                        seg.append((d, F, av, ah, af * rng.uniform(.8, 1.2), fric))
                    dc += d
            t += dc
            k += 1
        dur = np.maximum(np.round(np.array([s[0] for s in seg]) * 200), 1).astype(int)
        T = dur.sum() + 24
        rep = np.repeat(np.arange(len(seg)), dur)
        def piste(v, lisse):
            y = np.concatenate((np.full(8, v[0] if np.ndim(v[0]) else 0.0), v[rep], np.full(16, 0.0)))
            w = np.hanning(lisse + 2)[1:-1]
            return np.convolve(np.pad(y, lisse // 2, "edge"), w / w.sum(), "valid")[:T]
        FF = np.array([s[1] for s in seg])
        F = np.stack([np.convolve(np.pad(np.concatenate((np.full(8, FF[0, j]), FF[rep, j], np.full(16, FF[-1, j]))), 5, "edge"), np.hanning(13)[1:-1] / np.hanning(13).sum(), "valid")[:T] for j in range(3)], axis=1)
        av, ah, af = (piste(np.array([s[j] for s in seg], float), l) for j, l in ((2, 7), (3, 5), (4, 4)))
        fric, der = np.zeros((T, 2)), (4000, 3000)
        cs = [s[5] for s in seg]
        for j in range(len(cs) - 1, -1, -1):
            der = cs[j] or der
            cs[j] = der
        fr = np.array(cs, float)[rep]
        fric[:] = fr[-1]
        fric[8:8 + len(fr)] = fr
        u = np.linspace(0, 1, T)
        ampl = .5 + .6 * self.effort
        st = 2.5 * ampl - 6.5 * ampl * u - 2.5 * (u > .85) * (u - .85) / .15          # déclinaison puis chute finale (demi-tons)
        if question:
            st += 9 * ampl * np.clip((u - .8) / .2, 0, 1) ** 1.3
        tt = np.arange(T) / 200
        for ta, h in accents:
            st += 4.2 * ampl * h * np.exp(-.5 * ((tt - ta) / .075) ** 2)
        st += np.interp(tt, np.arange(0, tt[-1] + 1, .35), rng.normal(0, .5, len(np.arange(0, tt[-1] + 1, .35))))
        f0 = self.f0 * 2 ** (st / 12) * (1 - .025 * (af > .1))
        av = av * (1 - .35 * u) * (1 + .1 * rng.standard_normal())
        x = self.rend(rng, F, av, ah * .6, af, fric, f0)
        return x / (np.sqrt(np.mean(x ** 2)) + 1e-9)

    def rire(self, rng, nb=None):
        """Salve de « ha » : 4,5 à 5,5 par seconde, voix haute au départ, chaque coup plus grave, plus faible, plus court ; souffle entre deux."""
        nb = nb or int(rng.integers(3, 9))
        f = self.f0 * rng.uniform(1.5, 2.2)
        F0, AV, AH = [], [], []
        per = rng.uniform(.17, .22)
        base = np.array(VOYELLES[["^", "ae", "@", "a"][rng.integers(4)]], float)
        for k in range(nb):
            T = int(per * (1 + .035 * k) * rng.uniform(.9, 1.1) * 200)
            u = np.linspace(0, 1, T)
            v = np.clip(np.sin(np.pi * np.clip((u - .25) / .55, 0, 1)), 0, 1) ** .7
            a = (1 - .55 * k / nb) * (.6 if k == 0 else 1) * rng.uniform(.75, 1.1)
            AV.append(v * a * (rng.random() > .12))
            AH.append((.30 * np.exp(-.5 * ((u - .18) / .13) ** 2) + .16 * np.exp(-.5 * ((u - .92) / .1) ** 2)) * a)
            F0.append(f * (1 - .045 * k) * rng.uniform(.93, 1.07) * (1 + .13 * np.sin(np.pi * u) - .12 * u))
        AV, AH, F0 = map(np.concatenate, (AV, AH, F0))
        T = len(F0)
        F = np.tile(base * (1 + .1 * rng.normal()), (T, 1)) * (1 + .03 * np.sin(np.arange(T) / 9))[:, None]
        x = self.rend(rng, F, AV, AH, np.zeros(T), np.tile((4000., 3000.), (T, 1)), F0)
        return x / (np.sqrt(np.mean(x ** 2)) + 1e-9)

    def cri(self, rng, genre="wou"):
        """Appel ou « wou » de fête : voyelle tenue, grande courbe de hauteur."""
        d = rng.uniform(.5, 1.2)
        T = int(d * 200)
        u = np.linspace(0, 1, T)
        if genre == "wou":
            f0 = self.f0 * rng.uniform(1.9, 2.6) * (1 + .4 * np.sin(np.pi * u ** .7) - .25 * u)
            F = np.stack([np.interp(u, [0, .25, 1], [300, 380, 330]), np.interp(u, [0, .3, 1], [700, 950, 850]), np.full(T, 2250.)], axis=1)
        else:                                                       # « hé-oh »
            f0 = self.f0 * 1.75 * np.interp(u, [0, .15, .42, .5, .6, 1], [.9, 1.08, 1.0, 1.0, 1.22, .86])
            F = np.stack([np.interp(u, [0, .1, .4, .55, 1], [450, 530, 480, 560, 420]), np.interp(u, [0, .1, .38, .55, 1], [1700, 1850, 1950, 900, 800]), np.full(T, 2450.)], axis=1)
        av = np.interp(u, [0, .06, .4, .46, .54, .8, 1], [0, 1, .9, .55 if genre != "wou" else .95, 1, .85, 0])
        x = self.rend(rng, F, av, .25 * np.exp(-u * 25), np.zeros(T), np.tile((4000., 3000.), (T, 1)), f0)
        return x / (np.sqrt(np.mean(x ** 2)) + 1e-9)


# niveau d'une voix à 1 m selon l'effort, dB(A) : posée 58, élevée 65, forte 72, cri 82 (ordres de grandeur ANSI S3.5 / ISO 9921)
def niveau_voix(effort):
    return float(np.interp(effort, [0, .2, .45, .7, 1], [50, 57, 65, 73, 82]))


def conversation(rng, n, personnes=2, effort=.35, presence=.85, rires=.6, sexe=None):
    """Un groupe qui cause sur la durée de la boucle : tours de parole, silences, chevauchements, rires. -> liste de (i, signal calé à 1 m, no de personne)."""
    gens = [Voix(rng, sexe, np.clip(effort + rng.normal(0, .06), .05, .95)) for _ in range(personnes)]
    evts, t, fin, qui = [], rng.uniform(0, 3), n / SR, 0
    while t < fin - 1.5:
        if personnes > 1:
            qui = (qui + int(rng.integers(1, personnes))) % personnes
        v = gens[qui]
        reste = rng.choice([rng.uniform(.3, .9), rng.uniform(1.2, 4), rng.uniform(4, 9)], p=[.3, .45, .25])       # oui-oui, réplique, récit
        while reste > 0 and t < fin - 1:
            d = min(rng.uniform(.8, 2.8), reste + .3)
            x = v.phrase(rng, d)
            evts.append((n_(t), cale(x, niveau_voix(v.effort) + rng.normal(0, 1.5), .5), qui))
            t += len(x) / SR + rng.exponential(.16)
            reste -= d
        if rng.random() < rires * .12:
            for w in rng.choice(personnes, size=min(personnes, int(rng.integers(1, 3))), replace=False):
                evts.append((n_(t + rng.uniform(-.3, .25)), cale(gens[w].rire(rng), niveau_voix(v.effort) + rng.uniform(0, 4), .5), int(w)))
            t += rng.uniform(.6, 1.4)
        t += max(rng.normal(.25, .3), -.35) if rng.random() < presence else min(rng.exponential(3.0), 5)
    return evts
