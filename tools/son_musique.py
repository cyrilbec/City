"""Musiciens de tools/synthese_sons.py : instruments par modèle, et airs écrits pour le jeu (aucune mélodie existante).

Vents : onde de pression au bec reconstruite harmonique par harmonique à partir de la dynamique (plus on souffle, plus le front se raidit
et plus l'aigu sort : non-linéarité de propagation des cuivres), rayonnement du pavillon (passe-haut sous sa coupure), saxophone à perce
conique (impulsion de largeur fixe : |sinc|), une seule phrase continue par ligne : liaisons, coups de langue, ports de voix, vibrato tardif, souffle.
Cordes, piano, peaux et cymbales : modes."""
import math

import numpy as np
from scipy import signal

from son_modeles import SR, TAU, bande, bruit_g, db, decroit, env, filtre_fft, filtre_g, gauche, impulsion, joint, lent, modes, n_, passe_bas, passe_haut, points, pose, reverb, temps

TEMPS = 11.6666667 / 24          # durée d'un temps des musiciens du jeu (123,4 à la noire, docs/UNREAL.md « Musiciens (M9) »)
FC = 400                         # cadence des commandes (Hz)


def hz(m):
    return 440 * 2 ** ((np.asarray(m, float) - 69) / 12)


# ------------------------------------------------------------------ vents et archets
def _db(*pts):
    return points(*pts)


INSTR = {
    # F(dynamique) : pente du spectre au bec (Hz par neper) ; pav : coupure du pavillon ; corps : formants ; att : montée (s) ; port : port de voix (demi-tons, s)
    "trompette": dict(F=(420, 2900), pav=1250, corps=_db((200, 0), (900, 1), (1300, 4), (2200, 2), (4000, -1), (9000, -8)), att=.022, port=(-.55, .022), lie=.016, vib=(5.3, .22), souffle=.020, larg=(600, 6500), nh=30),
    "trombone": dict(F=(260, 1900), pav=640, corps=_db((80, 0), (450, 2), (700, 4), (1500, 0), (4000, -5)), att=.034, port=(-1.0, .040), lie=.075, vib=(4.8, .16), souffle=.018, larg=(300, 4000), nh=34),
    "souba": dict(F=(120, 640), pav=230, corps=_db((40, 0), (120, 2), (260, 3), (600, 0), (2000, -10)), att=.040, port=(-.5, .035), lie=.045, vib=(4.5, .03), souffle=.030, larg=(150, 1800), nh=34),
    "saxophone": dict(F=(900, 3800), pav=420, corps=_db((120, -2), (480, 3), (800, 0), (1300, 3), (2300, 0), (4000, -6), (9000, -16)), att=.030, port=(-.7, .035), lie=.012, vib=(5.2, .32), souffle=.055, larg=(500, 7000), nh=36, cone=.13),
    "clarinette": dict(F=(700, 2600), pav=500, corps=_db((150, 0), (1200, 1), (2500, -3), (6000, -14)), att=.030, port=(-.25, .02), lie=.010, vib=(5.0, .08), souffle=.028, larg=(700, 6000), nh=26, impair=.10),
    "violon": dict(F=(2600, 5200), pav=1, corps=_db((190, -14), (275, 2), (360, -3), (460, 4), (550, 3), (700, -4), (1000, 0), (1500, -4), (2500, 4), (3300, 2), (5000, -9), (10000, -24)), att=.055, port=(-.12, .02), lie=.030, vib=(5.6, .22), souffle=.022, larg=(900, 9000), nh=34),
    "alto": dict(F=(2200, 4300), pav=1, corps=_db((120, -12), (225, 2), (360, 3), (600, -2), (1100, 0), (2200, 2), (4000, -9), (9000, -24)), att=.065, port=(-.12, .02), lie=.035, vib=(5.3, .20), souffle=.022, larg=(700, 7000), nh=34),
    "violoncelle": dict(F=(1500, 3200), pav=1, corps=_db((60, -8), (105, 2), (180, 3), (260, -2), (500, 1), (1200, 0), (2200, 0), (4000, -12), (9000, -28)), att=.070, port=(-.12, .02), lie=.040, vib=(5.0, .18), souffle=.022, larg=(400, 5000), nh=38)}


def ligne(rng, inst, notes, n, boucle=True):
    """Une ligne monodique jouée d'un trait. notes : (début s, durée s, hauteur MIDI, force 0..1[, effet]) ; effets : 'glisse', 'chute', 'blues'."""
    I = INSTR[inst]
    T = int(math.ceil(n / SR * FC)) + 1
    tc = np.arange(T) / FC
    h_ = np.zeros(T)
    dyn = np.zeros(T)
    langue = []
    notes = sorted(notes)
    fin_prec, m_prec = -1.0, None
    accord = rng.normal(0, .03)                                     # justesse de l'instrument
    justesse = {}
    for k, nt in enumerate(notes):
        t0, d, m, g = nt[:4]
        fx = nt[4] if len(nt) > 4 else ""
        lie = m_prec is not None and t0 - fin_prec < .035 and "sec" not in fx
        a, b = int(round(t0 * FC)), int(round((t0 + d) * FC))
        r = int(.10 * FC)
        i = np.arange(max(a, 0), min(b + r, T))
        if not len(i):
            continue
        u = np.maximum(i / FC - t0, 0)
        j = justesse.setdefault(m, rng.normal(0, .045)) + rng.normal(0, .03) + accord
        p = np.full(len(i), m + j)
        if "blues" in fx:
            p += -.35 * np.exp(-u / .12) - .12
        if lie:
            tau = I["lie"] * (2.2 if "glisse" in fx else 1)
            p += (m_prec - m) * np.exp(-u / tau)
        else:
            s, tau = I["port"]
            p += s * rng.uniform(.3, 1.6) * (3 if "glisse" in fx else 1) * np.exp(-u / (tau * (2.5 if "glisse" in fx else 1)))
        fv, pv = I["vib"]
        debut = rng.uniform(.16, .28)
        vib = np.clip((u - debut) / .3, 0, 1) * (d > .34)
        phv = TAU * np.cumsum(fv * (1 + .06 * np.sin(u * 3 + k)) * np.ones(len(i))) / FC + rng.uniform(0, 6)
        p += pv * rng.uniform(.6, 1.2) * vib * np.sin(phv)
        if "chute" in fx:
            p -= 5 * np.clip((u - d * .55) / (d * .5), 0, 1) ** 1.6
        e = g * (1 - np.exp(-(u / I["att"]) ** 1.7)) * (.84 + .16 * np.exp(-u / .09) + .10 * np.sin(np.pi * np.clip(u / d, 0, 1)) * (d > .5))
        e *= 1 + .05 * vib * np.sin(phv + .6)
        if lie:
            e = np.maximum(e, g * (1 - .35 * np.exp(-((u - .008) / .012) ** 2)))
        rel = .035 if d < .3 else .055
        e *= np.where(u > d, np.exp(-(u - d) / rel), 1)
        if "chute" in fx:
            e *= 1 - .8 * np.clip((u - d * .6) / (d * .5), 0, 1)
        h_[i] = p
        dyn[i] = np.where(u > d, np.maximum(e, 0), e)
        if not lie:
            langue.append((t0, g))
        fin_prec, m_prec = t0 + d, m
    if not notes:
        return np.zeros(n)
    vide = h_ == 0
    h_[vide] = np.interp(tc[vide], tc[~vide], h_[~vide])
    dyn[-2:] = 0
    dyn *= 1 + .05 * np.convolve(rng.standard_normal(T + 30), np.hanning(33)[1:-1] / 4, "same")[:T]
    h_ += .035 * np.convolve(rng.standard_normal(T + 24), np.hanning(27)[1:-1] / 3.6, "same")[:T]
    f = hz(h_)
    x = np.zeros(n)
    i = np.arange(n) * FC / SR
    fa = np.interp(i, np.arange(T), f)
    ph = np.cumsum(fa) / SR
    F0, F1 = I["F"]
    pente = F0 + (F1 - F0) * np.clip(dyn, 0, 1.1) ** 1.5
    actif = np.interp(i, np.arange(T), dyn) > 1e-4
    ph_a = TAU * (ph[actif] % 1.0)
    ia = i[actif]
    lent_h = [gauche(rng, T * 120, 6)[::120][:T] if T * 120 < 3e6 else np.interp(np.arange(T), np.linspace(0, T, 4096), np.convolve(rng.standard_normal(4096), np.ones(3) / 1.7, "same")) for _ in range(3)]
    y = np.zeros(len(ia))
    for h in range(1, I["nh"] + 1):
        fh = h * f
        if fh.min() > 15000:
            break
        a = np.exp(-fh / pente)
        if "cone" in I:
            a = a * np.abs(np.sinc(h * I["cone"])) * 1.4
        if "impair" in I and h % 2 == 0:
            a = a * np.clip(I["impair"] + fh / 5000, 0, 1)
        if I["pav"] > 1:
            a = a * (fh / I["pav"]) / np.sqrt(1 + (fh / I["pav"]) ** 2)
        elif h > 1:
            a = a / h ** .75
        a = a * I["corps"](fh) * dyn ** .9 * (1 + (.03 + .012 * min(h, 10)) * lent_h[h % 3]) * (fh < 15000)
        y += np.interp(ia, np.arange(T), a) * np.sin(h * ph_a + (.11 * h * h if I["pav"] < 700 else .35 * h))
    x[actif] = y
    ref = np.sqrt(np.mean(y ** 2)) + 1e-9
    # souffle (ou archet) : passe par l'instrument, modulé par l'onde
    da = np.interp(i, np.arange(T), dyn)
    s = bande(rng.standard_normal(n), *I["larg"]) * da ** .7 * (.55 + .45 * np.sin(TAU * ph))
    x += s / (s.std() + 1e-9) * ref * I["souffle"] * 1.6
    for t0, g in langue:                                            # coup de langue, mise en vibration
        m = n_(.018)
        c = bande(rng.standard_normal(m), I["larg"][0] * .7, I["larg"][1] * .8) * decroit(m, .004, .0015)
        pose(x, c, n_(t0 + .001), ref * .16 * g, False)
    if inst in ("saxophone", "clarinette"):                         # clés
        for nt in notes:
            if rng.random() < .6:
                pose(x, modes([(rng.uniform(700, 1100), 1, .004), (rng.uniform(1700, 2600), .6, .003)], .03, rng, .0004), n_(max(nt[0] - .004, 0)), ref * .07 * rng.uniform(.3, 1), False)
    return x / ref


# ------------------------------------------------------------------ cordes pincées et frappées
_cache = {}


def corde(rng, m, d, genre, force=.8, var=0):
    """Corde raide par ses partiels : amorce selon le point d'attaque, étouffement qui croît avec la fréquence, caisse. Mémorisée (hauteur, genre, nuance, variante)."""
    q = (genre, round(float(m), 2), round(force * 4), var)
    if q not in _cache:
        P = {"guitare": (.00006, .18, .9, 2.2, .35), "electrique": (.00004, .12, .35, 3.0, .5), "contrebasse": (.00012, .22, 2.2, 5.0, .22), "basse": (.00008, .10, .8, 3.2, .3),
             "piano": (.00045, .12, .55, 1.0, .5)}[genre]
        B, pos, b0, b1, dur_ = P
        r = np.random.default_rng(int(m * 100) + var * 7919)
        f0 = float(hz(m)) * 2 ** (r.normal(0, .025 if genre != "piano" else .012) / 12)
        T = {"guitare": 2.2, "electrique": 2.6, "contrebasse": 1.4, "basse": 1.6, "piano": 3.2}[genre]
        n = n_(T)
        t = temps(n)
        x = np.zeros(n)
        if genre == "piano":
            B = .00025 * 2 ** ((m - 48) / 14)
            b0 = .35 * 2 ** ((m - 48) / 13)
        coupe = {"guitare": 4200, "electrique": 1900, "contrebasse": 600, "basse": 900, "piano": 1500}[genre] * (.45 + .8 * force)
        voix = ((1, 0), (.8, .02), (.6, -.03)) if genre == "piano" and m > 40 else ((1, 0), (.35, .015))
        for ga, de in voix:                                          # trois cordes du piano, ou deux polarisations
            de = de * r.uniform(.5, 1.5) * (2.4 if genre == "piano" else 1)     # bastringue
            for h in range(1, 36):
                fh = f0 * 2 ** (de / 12) * h * math.sqrt(1 + B * h * h)
                if fh > 9000:
                    break
                a = abs(math.sin(math.pi * h * pos * r.uniform(.98, 1.02))) / h ** {"guitare": .5, "piano": .6}.get(genre, .9) / (1 + (fh / coupe) ** 2)
                tau = 1 / (b0 + b1 * (fh / 1000) ** 1.3)
                k = min(n, n_(tau * 7))
                e = np.exp(-t[:k] / tau) if genre != "piano" else .75 * np.exp(-t[:k] / (tau * .35)) + .25 * np.exp(-t[:k] / (tau * 1.6))
                x[:k] += ga * a * e * np.sin(TAU * fh * t[:k])
        k = n_(.0025 if genre != "contrebasse" else .006)
        x[:k] *= np.linspace(0, 1, k) ** .7
        ref = np.abs(x).max()
        caisse = {"guitare": ((102, .5, .03), (205, .5, .02), (390, .3, .012), (2300, .06, .003)), "contrebasse": ((62, .5, .05), (105, .5, .035), (210, .3, .02), (900, .10, .006)),
                  "piano": ((95, .25, .04), (170, .3, .03), (340, .25, .02), (900, .12, .008)), "electrique": ((1900, .05, .003),), "basse": ((700, .08, .004),)}[genre]
        x = joint(x, ref * .35 * modes(caisse, .25, r, .0007))
        if genre in ("guitare", "contrebasse"):
            x = filtre_g(x, points((50, -4), (100, 2), (210, 2), (450, -1), (1200, 0), (4000, -4), (12000, -18)))
        _cache[q] = (x / np.abs(x).max()).astype(np.float32)
    x = _cache[q]
    k = min(len(x), n_(d + .12))
    y = x[:k].astype(float) * force
    r_ = min(n_(.09), k)
    y[k - r_:] *= .5 + .5 * np.cos(np.pi * np.arange(r_) / r_)
    return y


# ------------------------------------------------------------------ peaux et cymbales
def caisse_claire(rng, g=1.0, balai=False):
    """Peau (modes de Bessel tirés par l'air), timbre : les fils de la peau du dessous claquent tant qu'elle bouge."""
    f = 186 * (1 + .015 * rng.standard_normal())
    pos = rng.uniform(.1, .6)
    peau = [(f, 1, .055), (f * 1.62, .7 * pos * 1.6, .045), (f * 2.18, .5 * pos * 1.4, .032), (f * 2.34, .4, .03), (f * 2.75, .35 * pos, .022), (f * 3.4, .25, .016), (f * 4.3, .15, .01)]
    x = modes([(q * (1 + .03 * g), a, t) for q, a, t in peau], .3, rng, .0009 / (.5 + .7 * g))
    n = n_(.26)
    t = temps(n)
    env_t = (np.exp(-t / (.030 + .030 * g)) + .22 * np.exp(-t / .09)) * (1 - np.exp(-t / .0012))
    batt = .55 + .45 * np.abs(np.sin(TAU * f * .5 * t))
    fils = bruit_g(rng, n, points((250, -24), (900, -8), (2300, 0), (5000, 1), (9000, -4), (15000, -14))) * env_t * batt
    return joint(x / np.abs(x).max() * .55, fils * (.30 + .14 * g), impulsion(rng, .0004, .5 * g)) * g


def grosse_caisse(rng, g=1.0):
    n = n_(.6)
    t = temps(n)
    f = 58 + 26 * g * np.exp(-t / .022) + 6 * np.exp(-t / .12)
    x = np.sin(TAU * np.cumsum(f) / SR) * decroit(n, .13, .002)
    x = joint(x, .5 * modes([(97, 1, .09), (141, .7, .06), (189, .5, .045), (243, .4, .03), (330, .3, .02)], .5, rng, .003),
              .5 * modes([(620, 1, .006), (1150, .6, .004), (2100, .35, .0025)], .05, rng, .0008), impulsion(rng, .0012, .25))
    return x * g


def _modes_cymbale(genre):
    r = np.random.default_rng({"main": 3, "ride": 4, "charley": 5}[genre])
    nb = 1500
    f = np.sort(r.uniform(.015, 1, nb) ** .9) * 15500
    f = f[f > 280]
    tau = {"main": .20, "ride": .9, "charley": .05}[genre] * (f / 3000) ** -.55 * r.uniform(.6, 1.5, len(f))
    a = r.uniform(.2, 1, len(f)) * points((300, -10), (800, -4), (3000, 0), (8000, 0), (15000, -8))(f)
    return f, a, tau


_CYM = {}


def cymbale(rng, genre="main", g=1.0, var=0):
    """Plaque mince : densité de modes constante ; l'énergie passe du grave à l'aigu dans les 10 à 30 premières ms, puis l'aigu meurt d'abord."""
    var = var % 4
    if (genre, var) not in _CYM:
        r = np.random.default_rng(100 + var)
        f, a, tau = _modes_cymbale(genre)
        n = n_({"main": 1.3, "ride": 2.4, "charley": .3}[genre])
        t = temps(n)
        x = np.zeros(n)
        for fi, ai, ti in zip(f, a * r.uniform(.4, 1.3, len(f)), tau):
            k = min(n, n_(ti * 6))
            x[:k] += ai * (1 - np.exp(-t[:k] / (.0004 + .000002 * fi * (genre != "charley")))) * np.exp(-t[:k] / ti) * np.sin(TAU * fi * t[:k] + r.uniform(0, 6))
        x = joint(x / np.abs(x).max(), impulsion(r, .0002, .5))
        _CYM[genre, var] = x * env(len(x), 0, .1)
    return _CYM[genre, var] * g


def balais(rng, n, temps_s, n_temps):
    """Balais : cercle continu sur la peau grenée, accent sur 2 et 4."""
    t = temps(n) / temps_s
    e = .35 + .4 * (.5 - .5 * np.cos(TAU * t)) ** 1.5 + .25 * (.5 + .5 * np.cos(TAU * (t / 2 - .5))) ** 6
    return bruit_g(rng, n, points((300, -20), (1200, -7), (3500, 0), (8000, -3), (15000, -14))) * e * (1 + .12 * gauche(rng, n, 20))


# ------------------------------------------------------------------ fanfare et solistes : blues en 12 mesures, 96 temps par morceau
GRILLE = [0, 5, 0, 0, 5, 5, 0, 0, 7, 5, 0, 7]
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
    [(0, 1.66, 12), (2.66, .34, 7), (3, .66, 9), (3.66, .34, 11)]]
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
    [(0, 1, 12), (1, 1, 7), (2, 2, 12)]]


def replie(m, haut, bas=0):
    while m > haut:
        m -= 12
    while m < bas:
        m += 12
    return m


def phrase_vent(rng, brut, retard=.0, tenue=.93):
    """(temps, durée en temps, hauteur, force, effet) -> notes en secondes : placement humain (retard propre au joueur, dérive lente, petites avances), liaisons."""
    notes, derive = [], 0.0
    for k, (b, d, m, g, fx) in enumerate(brut):
        derive = .85 * derive + rng.normal(0, .004)
        t = max(b * TEMPS + retard + derive + rng.normal(0, .005), 0)
        suiv = brut[k + 1][0] if k + 1 < len(brut) else 1e9
        lie = suiv - (b + d) < .05 and rng.random() < .45
        dur = (suiv - b) * TEMPS + .004 if lie else d * TEMPS * tenue * rng.uniform(.88, 1.02)
        notes.append((t, max(dur, .06), m, float(np.clip(g * rng.uniform(.88, 1.1), .2, 1)), fx))
    return notes


def morceau(rng, air, inst):
    """Piste d'un instrument, exactement 96 temps, premier temps au début du fichier. fanfare_a et solo_a en si bémol, fanfare_b et solo_b en fa."""
    ton, chorus = {"fanfare_a": (58, (MELODIE, REPONSE)), "fanfare_b": (53, (REPONSE, MELODIE)), "solo_a": (58, (MELODIE, REPONSE)), "solo_b": (53, (REPONSE, MELODIE))}[air]
    n = n_(96 * TEMPS)
    x = np.zeros(n)
    solo = air.startswith("solo")
    brut = []

    def frappe(y, b, g=1.0, flou=.004):
        pose(x, y, max(n_(b * TEMPS + rng.normal(0, flou)), 0) if b < .01 else n_(b * TEMPS + rng.normal(0, flou)), g)

    for c, melodie in enumerate(chorus):
        for mes in range(12):
            b0, acc = c * 48 + mes * 4, GRILLE[mes]
            if inst in ("trompette", "saxophone_solo"):
                haut = 79 if inst == "trompette" else 75
                for j, (t_, d_, deg) in enumerate(melodie[mes]):
                    m = replie(ton + deg, haut)
                    fx = "blues" if deg % 12 in (3, 4, 10) and rng.random() < .5 else ("glisse" if d_ >= 1 and rng.random() < .2 else ("chute" if d_ >= 1.3 and rng.random() < .3 and mes % 4 == 3 else ""))
                    g = (.80 if t_ % 1 == 0 else .66) + .10 * (d_ >= 1) + .06 * c
                    if solo and d_ >= 1 and rng.random() < .28:      # broderie : la note est préparée par sa voisine
                        brut += [(b0 + t_, .16, m + (2 if rng.random() < .5 else -1), g * .8, ""), (b0 + t_ + .16, .17, m, g * .8, ""), (b0 + t_ + .33, d_ - .33, m, g, fx)]
                    else:
                        brut.append((b0 + t_, d_, m, g, fx))
                if solo and mes % 4 == 3 and rng.random() < .8:      # le soliste finit la carrure par un trait
                    dern = brut[-1]
                    if dern[0] + dern[1] < b0 + 3.05:
                        g_ = [0, 3, 5, 7, 10, 12]
                        k0 = int(rng.integers(0, 3))
                        for q in range(3):
                            brut.append((b0 + 3 + q / 3, .33, replie(ton + acc + g_[k0 + q], haut), .6 + .06 * q, ""))
            elif inst == "saxophone":                               # contrechant : tierce et septième, puis réponses
                motif = ((0, 1.8, 4, ""), (2, 1.0, 7, ""), (3.66, .34, 9 if mes % 2 else 10, "")) if (mes + c) % 3 else ((.66, .34, 7, ""), (1, .66, 9, ""), (1.66, .34, 10, ""), (2, 1.6, 12, "glisse"))
                for t_, d_, deg, fx in motif:
                    brut.append((b0 + t_, d_, replie(ton + acc + deg, 70), .62 + .1 * (t_ % 1 == 0), fx))
            elif inst == "trombone":                                # glissés et réponses dans les trous de la trompette
                motif = [(1, .9, 7, "glisse"), (3, .9, 4, "")] if mes % 2 == 0 else [(.66, .34, 2, ""), (1, .9, 4, "glisse"), (3, .66, 0, ""), (3.66, .34, -1, "")]
                if mes % 4 == 3:
                    motif = [(0, .9, 0, ""), (1.66, 2.1, 7, "glisse")]
                for t_, d_, deg, fx in motif:
                    brut.append((b0 + t_, d_, ton - 12 + acc + deg, .74 + .08 * (fx != ""), fx))
            elif inst == "souba":
                base = replie(ton - 24 + acc, 99, 34)
                s = ((0, .62, 0), (2, .62, 7 if base < 42 else -5)) if mes % 4 != 3 else ((0, .7, 0), (1, .7, 4), (2, .7, 7), (3, .7, 9))
                if mes % 4 == 1:
                    s = s + ((3.66, .3, 0),)
                for t_, d_, deg in s:
                    brut.append((b0 + t_, d_, base + deg, .85 if t_ == 0 else .74, "sec"))
            elif inst == "guitare":                                 # pouce en alternance, accords de septième à contretemps, petites basses chromatiques
                r = ton - 12 + acc
                for t_ in (0, 2):
                    frappe(corde(rng, r - 12 + (0 if t_ == 0 else 7), 1.7 * TEMPS, "guitare", rng.uniform(.75, 1), c), b0 + t_, .75, .006)
                if mes % 4 == 3:
                    frappe(corde(rng, r - 12 + 11, .8 * TEMPS, "guitare", .6), b0 + 3.4, .7)
                for t_ in (1, 3, 3.66) if mes % 2 else (1, 2.66, 3):
                    voix, haut = (4, 10, 12, 16), t_ != int(t_)
                    ordre = voix if not haut else voix[::-1]
                    for j, deg in enumerate(ordre):
                        frappe(corde(rng, r + deg, TEMPS * (.55 if not haut else .28), "guitare", rng.uniform(.5, .8), int(rng.integers(2))), b0 + t_ + j * (.022 if not haut else .012), .52 if not haut else .36, .002)
                if (mes % 4) in (1, 3):                             # la mélodie passe entre les accords
                    for t_, d_, deg in melodie[mes][:3]:
                        frappe(corde(rng, replie(ton + deg, 70), d_ * TEMPS, "guitare", .85), b0 + t_ + .02, .55, .006)
            elif inst == "caisse":                                  # seconde ligne : le balancement tombe entre le ternaire et le binaire
                for t_, g in ((0, .30), (.62, .22), (1, .95), (1.62, .25), (2, .28), (2.36, .16), (2.64, .72), (3, .95), (3.33, .22), (3.64, .50)):
                    frappe(caisse_claire(rng, float(np.clip(g * rng.uniform(.75, 1.2), .08, 1))), b0 + t_, .85, .005)
                if mes % 4 == 3:                                    # roulé : rebonds serrés qui enflent
                    b = 2.5
                    while b < 3.95:
                        frappe(caisse_claire(rng, .12 + .28 * (b - 2.5) / 1.45), b0 + b, .8, .0015)
                        b += .085
            elif inst == "grosse_caisse":
                for t_, g in ((0, 1.0), (2, .78)) + (((3.62, .92),) if mes % 2 else ((1.64, .42),)):
                    frappe(grosse_caisse(rng, g * rng.uniform(.88, 1.06)), b0 + t_, 1, .005)
                for t_, g in ((0, .35), (.64, .4), (1, 1), (1.64, .4), (2, .4), (2.64, .5), (3, 1), (3.64, .45)):
                    frappe(cymbale(rng, "main", g * rng.uniform(.75, 1.1), int(rng.integers(4))), b0 + t_, .30, .005)
    if brut:
        nom = {"saxophone_solo": "saxophone"}.get(inst, inst)
        retard = {"trompette": .012, "saxophone": .018, "trombone": .022, "souba": .004}[nom]
        x = ligne(rng, nom, phrase_vent(rng, sorted(brut), retard, .72 if inst == "souba" else .93), n)
    return x


def piste(rng, air, inst):
    """Piste finie : presque sèche (l'instrument est placé sur son musicien, le moteur ajoute le lieu), un écho de sol et de façade."""
    x = morceau(rng, air, inst)
    if inst in ("souba", "grosse_caisse"):
        x = filtre_fft(x, 32)
    return reverb(x, rng, .5, .07, .011, 4500, True)


# ------------------------------------------------------------------ orchestres des bars : grille, carrure, improvisation dirigée par les accords
GAMMES = {"maj": (0, 2, 4, 5, 7, 9, 11), "7": (0, 2, 4, 5, 7, 9, 10), "m": (0, 2, 3, 5, 7, 9, 10), "blues": (0, 3, 5, 6, 7, 10)}
ACCORDS = {"maj": (0, 4, 7, 11), "7": (0, 4, 7, 10), "m": (0, 3, 7, 10)}
# deux grilles de 32 mesures écrites pour le jeu : (degré, qualité) par mesure
GRILLE_A = [(0, "maj"), (9, "7"), (2, "m"), (7, "7"), (4, "m"), (9, "7"), (2, "7"), (7, "7")]
GRILLE_A2 = [(0, "maj"), (0, "7"), (5, "maj"), (5, "m"), (0, "maj"), (7, "7"), (0, "maj"), (7, "7")]
GRILLE_B = [(5, "maj"), (5, "m"), (4, "m"), (9, "7"), (2, "7"), (2, "7"), (7, "7"), (7, "7")]
GRILLES = {"jazz": GRILLE_A + GRILLE_A2 + GRILLE_B + GRILLE_A2, "stride": GRILLE_A2 + GRILLE_A + GRILLE_B + GRILLE_A2,
           "blues": [(d, "7") for d in GRILLE], "funk": [(0, "7"), (0, "7"), (0, "7"), (5, "7")]}


def improvise(rng, grille, ton, mesures, bas, haut, dens=.62, gamme=None, swing=.62, repos=.33):
    """Ligne : notes d'accord sur les temps forts, gamme entre, contours courts qui changent de sens, phrases de une à trois mesures puis respiration ; motifs repris."""
    notes, m, sens, motif = [], ton + 7, 1, None
    k = 0
    while k < mesures:
        lon = int(rng.integers(1, 4))
        if rng.random() < repos:
            k += 1
            continue
        for mes in range(k, min(k + lon, mesures)):
            d, q = grille[mes % len(grille)]
            acc = [ton + d + a for a in ACCORDS[q]]
            sc = [ton + g for g in GAMMES["blues"]] if gamme == "blues" else [ton + d + a for a in GAMMES[q]]
            if motif is None or rng.random() < .6:
                motif = [(b + s, rng.random()) for b in range(4) for s in (0, swing) if rng.random() < (dens + .2 if s == 0 else dens - .1)]
            for j, (b, _) in enumerate(motif):
                pool = acc if b % 2 == 0 else sc
                cand = [p + 12 * o for p in pool for o in range(-2, 3) if bas <= p + 12 * o <= haut and p + 12 * o != m]
                if m > haut - 3:
                    sens = -1
                elif m < bas + 3:
                    sens = 1
                elif rng.random() < .25:
                    sens = -sens
                w = np.array([math.exp(-abs(c - (m + 2.0 * sens)) / 1.8) for c in cand])
                m = int(rng.choice(cand, p=w / w.sum()))
                suiv = motif[j + 1][0] if j + 1 < len(motif) else 4
                notes.append((mes * 4 + b, min((suiv - b) * rng.choice([.9, 1.0]), 1.8), m, .62 + .18 * (b % 1 != 0) + rng.uniform(-.1, .12), "blues" if gamme == "blues" and rng.random() < .3 else ""))
        k += lon
    return notes


def marche(rng, grille, ton, mesures, bas=28, haut=48):
    """Contrebasse qui marche : fondamentale sur 1, notes d'accord, approche chromatique de la mesure suivante sur 4."""
    r, m = [], None
    for k in range(mesures):
        d, q = grille[k % len(grille)]
        d2, _ = grille[(k + 1) % len(grille)]
        f = replie(ton + d - 24, haut - 5, bas)
        s = replie(ton + d2 - 24, haut - 5, bas)
        a = ACCORDS[q]
        milieu = [f + a[int(rng.integers(1, 3))], f + a[2] if rng.random() < .6 else f + a[1] - (12 if f + a[1] > haut else 0)]
        for b, p in enumerate((f, *milieu, s + (1 if rng.random() < .5 else -1))):
            r.append((k * 4 + b, p))
    return r


def _orchestre(rng, duree, mesures):
    n = n_(duree)
    ts = duree / (mesures * 4)
    x = {}

    def bus(nom):
        return x.setdefault(nom, np.zeros(n))

    def pose_t(nom, y, b, g=1.0, flou=.006):
        pose(bus(nom), y, n_(b * ts + rng.normal(0, flou)), g)
    return n, ts, x, bus, pose_t


def _mixe(rng, x, gains, salle=(.55, .22), f_haut=9000):
    y = sum(v / (np.sqrt(np.mean(v ** 2)) + 1e-9) * db(gains[k]) for k, v in x.items())
    return filtre_fft(reverb(y, rng, salle[0], salle[1], .006, 5000, True), 38, f_haut, 1)


def _secondes(rng, notes, ts, retard=.01, tenue=.95):
    r = []
    for k, (b, d, m, g, fx) in enumerate(notes):
        suiv = notes[k + 1][0] if k + 1 < len(notes) else 1e9
        lie = suiv - (b + d) < .12 and rng.random() < .5
        r.append((max(b * ts + retard + rng.normal(0, .006), 0), max(((suiv - b) if lie else d * tenue) * ts, .07), m, float(np.clip(g, .2, 1)), fx))
    return r


def bar_jazz(rng, k):
    """Quartette de petite salle : contrebasse, balais et cymbale, piano qui ponctue, trompette bouchée (0) ou clarinette (1)."""
    duree, mesures = [(61, 32), (67, 36)][k]
    n, ts, x, bus, P = _orchestre(rng, duree, mesures)
    ton = [53, 58][k]
    G = GRILLES["jazz"] + (GRILLE_A2[:4] if mesures > 32 else [])
    for b, m in marche(rng, G, ton, mesures):
        P("basse", corde(rng, m, ts * .95, "contrebasse", rng.uniform(.7, 1), int(rng.integers(2))), b)
        if rng.random() < .12:
            P("basse", corde(rng, m, ts * .3, "contrebasse", .5), b + .64, .6)
    bus("balais")[:] += balais(rng, n, ts, mesures * 4)
    for b in range(mesures * 4):
        P("cymb", cymbale(rng, "ride", rng.uniform(.6, 1), b), b, 1 if b % 2 else .75)
        if b % 2:
            P("cymb", cymbale(rng, "ride", rng.uniform(.4, .8), b + 1), b + .64, .6)
            P("cymb", cymbale(rng, "charley", .8, b), b, .9)
        if rng.random() < .16:
            P("balais", caisse_claire(rng, rng.uniform(.15, .4)), b + (.64 if rng.random() < .7 else 0), 2.5)
    for mes in range(mesures):                                      # piano : voicings sans fondamentale, placements qui changent
        d, q = G[mes % len(G)]
        a = ACCORDS[q]
        for b in ((0, 1.64), (1.64,), (.64, 3), (1, 2.64), (0,), (2.64,))[rng.integers(6)]:
            g = rng.uniform(.35, .65)
            for v in (a[1], a[3], a[2] + 12, 14 + (d % 2)):
                P("piano", corde(rng, replie(ton + d + v, 74, 55), ts * (.4 if rng.random() < .6 else 1.4), "piano", g), mes * 4 + b, g, .004)
    chant = improvise(rng, G, ton + 12, mesures, 60, 80, .62, repos=.38)
    bus("chant")[:] += ligne(rng, ["trompette", "clarinette"][k], [(t, d, m, g * .62, f) for t, d, m, g, f in _secondes(rng, chant, ts, .02)], n)
    if k == 0:                                                      # sourdine : le milieu ressort
        x["chant"] = filtre_g(x["chant"], points((200, -14), (800, -4), (1700, 4), (2800, 2), (5000, -8), (10000, -22)))
    return _mixe(rng, x, {"basse": -2, "balais": -15, "cymb": -17, "piano": -5, "chant": -2})


def bar_blues(rng, k):
    """Shuffle lent : guitare électrique à la limite de la saturation, basse, caisse claire sur 2 et 4."""
    duree, mesures = [(59, 24), (71, 24)][k]
    n, ts, x, bus, P = _orchestre(rng, duree, mesures)
    ton, G = [52, 57][k], GRILLES["blues"]
    for mes in range(mesures):
        r = replie(ton - 24 + G[mes % 12][0], 45, 28)
        for b, d in ((0, 0), (.66, 0), (1, 4), (1.66, 4), (2, 7), (2.66, 7), (3, 9), (3.66, 7)):
            if b % 1 == 0 or rng.random() < .55:
                P("basse", corde(rng, r + d, ts * (.62 if b % 1 == 0 else .3), "basse", .9 if b % 1 == 0 else .6), mes * 4 + b)
        for b in range(4):
            P("bat", grosse_caisse(rng, .8), mes * 4 + b, 1.0 if b % 2 == 0 else .25)
            if b % 2:
                P("bat", caisse_claire(rng, rng.uniform(.75, .95)), mes * 4 + b, 1.1)
            elif rng.random() < .3:
                P("bat", caisse_claire(rng, .18), mes * 4 + b + .66, 1)
            for s, g in ((0, .9), (.66, .55)):
                P("cymb", cymbale(rng, "charley", g * rng.uniform(.7, 1.1), int(rng.integers(4))), mes * 4 + b + s)
        for b in (0, 1, 2, 3):                                      # rythmique : quinte, sixte
            for d in (0, 7 if b % 2 == 0 else 9):
                P("ryth", corde(rng, r + 12 + d, ts * .55, "electrique", .7), mes * 4 + b)
                P("ryth", corde(rng, r + 12 + d, ts * .25, "electrique", .45), mes * 4 + b + .66, .7)
    chant = improvise(rng, G, ton + 12, mesures, 62, 81, .5, "blues", .66, .42)
    g = bus("solo")
    for t, d, m, f, fx in _secondes(rng, chant, ts, .015):          # corde tirée : la hauteur arrive par en dessous, vibrato du doigt
        y = corde(rng, m, max(d, .12), "electrique", f)
        u = temps(len(y))
        de = -(1.6 if fx else .15) * np.exp(-u / (.07 if fx else .015)) + .22 * np.clip((u - .22) / .2, 0, 1) * np.sin(TAU * 5.4 * u)
        y = np.interp(np.cumsum(2 ** (de / 12)), np.arange(len(y)), y, 0, 0)
        pose(g, y, n_(t), 1)
    for nom, gain in (("solo", 5.0), ("ryth", 2.6)):                 # ampli à lampes : écrêtage dissymétrique puis haut-parleur de 30 cm
        y = x[nom] / (np.sqrt(np.mean(x[nom] ** 2)) + 1e-9) * .22 * gain
        y = np.tanh(y + .18) - math.tanh(.18)
        x[nom] = filtre_g(y, points((60, -18), (110, 0), (400, -3), (1200, 0), (2800, 5), (4200, 0), (5500, -14), (9000, -40)))
    return _mixe(rng, x, {"basse": -1, "bat": -2, "cymb": -16, "ryth": -8, "solo": -2}, (.5, .18))


def bar_funk(rng, k=0):
    """Rue Bourbon le soir : basse et batterie devant, riffs de cuivres à l'unisson."""
    duree, mesures = 63, 28
    n, ts, x, bus, P = _orchestre(rng, duree, mesures)
    ton, G = 52, GRILLES["funk"]
    motif_b = [(0, 0, .5), (.75, 0, .2), (1.5, 10, .3), (2, 12, .2), (2.5, 7, .3), (3.25, 5, .2), (3.5, 6, .3)]
    riffs = [[(0, .3, 7), (.75, .2, 10), (1.5, .6, 12)], [(1, .25, 12), (1.5, .25, 10), (2, .25, 7), (2.75, 1.0, 10)], [(.5, .2, 15), (.75, .2, 14), (1, .5, 12), (2.5, .25, 10), (3, .8, 7)]]
    tp, sx, tb = [], [], []
    for mes in range(mesures):
        r = 28 + (G[mes % 4][0])
        for b, d, l in motif_b:
            if b == 0 or rng.random() < .86:
                P("basse", corde(rng, r + d, ts * l * 1.6, "basse", rng.uniform(.75, 1)), mes * 4 + b, 1, .004)
        for b in (0, 1.75, 2.5) if mes % 2 else (0, .75, 2.25):
            P("bat", grosse_caisse(rng, 1), mes * 4 + b, 1.2, .003)
        for b in (1, 3):
            P("bat", caisse_claire(rng, .95), mes * 4 + b, 1.25, .003)
        for b in (.75, 1.75, 2.25, 3.75):
            if rng.random() < .5:
                P("bat", caisse_claire(rng, .15), mes * 4 + b, 1, .004)
        for s in range(8):
            P("cymb", cymbale(rng, "charley", (.9 if s % 2 == 0 else .55) * rng.uniform(.75, 1.1), int(rng.integers(4))), mes * 4 + s / 2, 1, .003)
        if mes % 8 == 0:
            P("crash", cymbale(rng, "ride", 1), mes * 4)
        for b in (.5, 1.25, 1.5, 2.75, 3.5):                        # guitare étouffée
            if rng.random() < .75:
                for d in (16, 22, 24):
                    P("guit", corde(rng, r + 12 + d, .05, "electrique", .7), mes * 4 + b, 1, .003)
        if mes % 8 >= 4 or mes % 4 == 3:
            for b, l, d in riffs[(mes // 4) % 3]:
                a = ton + G[mes % 4][0] + d
                tp.append((mes * 4 + b, l, a + 12, .95, "sec" if l < .4 else "chute" if l > .7 else ""))
                sx.append((mes * 4 + b, l, a + 7, .9, "sec"))
                tb.append((mes * 4 + b, l, a, .92, "sec"))
    for nom, l, ins in (("tp", tp, "trompette"), ("sx", sx, "saxophone"), ("tb", tb, "trombone")):
        bus(nom)[:] += ligne(rng, ins, _secondes(rng, l, ts, .004, .9), n)
    solo = improvise(rng, G, 64, mesures, 60, 79, .55, "blues", .5, .5)
    solo = [s for s in solo if int(s[0] // 4) % 8 < 4 and int(s[0] // 4) % 4 != 3]
    bus("solo")[:] += ligne(rng, "saxophone", _secondes(rng, solo, ts, .012), n)
    return _mixe(rng, x, {"basse": 0, "bat": 0, "cymb": -15, "crash": -24, "guit": -14, "tp": -7, "sx": -9, "tb": -8, "solo": -6}, (.6, .22))


def piano_bar(rng, k=0):
    """Piano droit un peu désaccordé : main gauche en pompe (basse, accord), main droite syncopée ; silence entre les deux morceaux."""
    n = n_(73)
    x = np.zeros(n)
    t0 = .4
    for ton, bpm, mesures in ((53, 176, 24), (48, 152, 20)):
        ts = 60 / bpm
        G = GRILLES["stride"]
        for mes in range(mesures):
            d, q = G[mes % 32]
            a = ACCORDS[q]
            ral = 1 + .25 * max(mes - mesures + 2, 0)
            for b, tierce in ((0, 0), (2, 1)):
                r = replie(ton + d - 24 + (7 if tierce else 0), 48, 31)
                for o in (0, 12):
                    pose(x, corde(rng, r + o, ts * 1.1, "piano", rng.uniform(.65, .85)), n_(t0 + (mes * 4 + b) * ts * ral + rng.normal(0, .007)), .8)
                for v in (a[1], a[2], a[3] if q != "maj" else 9):
                    pose(x, corde(rng, replie(ton + d + v, 64, 52), ts * .5, "piano", rng.uniform(.4, .55)), n_(t0 + (mes * 4 + b + 1) * ts * ral + rng.normal(0, .006)), .42)
        for b, l, m, g, _ in improvise(rng, G, ton + 24, mesures - 1, 65, 89, .72, None, .5, .1):
            pose(x, corde(rng, m, l * ts * 1.1, "piano", float(np.clip(g + .1, .3, 1))), n_(t0 + b * ts + rng.normal(0, .008)), .75)
            if rng.random() < .35:
                pose(x, corde(rng, m + 12 if m < 78 else m - 9, l * ts, "piano", g * .8), n_(t0 + b * ts + rng.normal(.004, .004)), .5)
        t0 += mesures * 4 * ts + rng.uniform(4, 5.5)
    return filtre_fft(reverb(x, rng, .5, .2, .006, 5000, True), 40, 8000, 1)


def quatuor(rng, k=0):
    """Quatuor à cordes, menuet lent écrit pour le jeu, comme un disque dans une vieille salle : bande étroite, léger pleurage, souffle."""
    duree, mesures = 89, 40                                         # 3 temps, 80,9 à la noire
    n = n_(duree)
    ts = duree / (mesures * 3)
    G = [(0, "maj"), (0, "maj"), (5, "maj"), (0, "maj"), (2, "m"), (7, "7"), (0, "maj"), (7, "7"), (7, "7"), (0, "maj"), (2, "7"), (7, "maj"), (5, "maj"), (0, "maj"), (7, "7"), (0, "maj")]
    ton, v1, v2, al, vc = 55, [], [], [], []
    m1 = ton + 19
    for mes in range(mesures):
        d, q = G[mes % 16]
        a = [0, 4, 7] if q == "maj" else list(ACCORDS[q])
        g = .55 + .12 * math.sin(TAU * mes / 8)
        vc.append((mes * 3, 1.9 if mes % 4 != 3 else 2.7, replie(ton - 12 + d, 57, 38), g, ""))
        for b in (1, 2):
            v2.append((mes * 3 + b, .7, replie(ton + d + a[1], 70, 57), g * .75, "sec"))
            al.append((mes * 3 + b, .7, replie(ton + d + a[2] - 12, 62, 50), g * .75, "sec"))
        rythme = [((0, 2), (2, 1)), ((0, 1), (1, .5), (1.5, .5), (2, 1)), ((0, 1.5), (1.5, .5), (2, 1)), ((0, 2.8),)][mes % 4]
        for b, l in rythme:                                          # chant : note d'accord sur les temps, marche conjointe
            pool = [ton + d + z + 12 * o for z in (a if b == 0 else (0, 2, 4, 5, 7, 9, 11) if q != "m" else GAMMES["m"]) for o in (0, 1, 2)]
            but = m1 + rng.choice([-2, -2, 2, 2, 4, -3]) * (1 if 68 < m1 < 80 else (-1 if m1 >= 80 else 1))
            cand = [p for p in pool if 66 <= p <= 84 and p != m1]
            m1 = min(cand, key=lambda p: abs(p - but))
            v1.append((mes * 3 + b, l * .97, m1, g + .15, ""))
    x = np.zeros(n)
    for ins, l, gain in (("violon", v1, 0), ("violon", v2, -7), ("alto", al, -7), ("violoncelle", vc, -3)):
        x += db(gain) * ligne(rng, ins, _secondes(rng, l, ts, .008, .96), n)
    x = reverb(x, rng, 1.2, .28, .012, 4500, True)
    t = temps(n)
    x = np.interp(t + .0011 * np.sin(TAU * 49 / 89 * t) * 1.0, t, x, period=duree)       # pleurage à 33 tours : 0,55 Hz
    x = filtre_fft(x, 130, 5200, 2)
    x = x / x.std() + .012 * bruit_g(rng, n, points((100, -6), (1000, 0), (4000, -2), (9000, -16)))
    for _ in range(60):
        pose(x, impulsion(rng, .0002, .35 * rng.uniform(.1, 1) ** 2), rng.integers(n))
    return x


def natchez(rng):
    """Calliope à vapeur, très loin sur le fleuve : sifflets faux, attaque qui monte avec la pression, vapeur."""
    air = [(0, 1, 7), (1, 1, 12), (2, .5, 11), (2.5, .5, 12), (3, 1, 16), (4, 2, 14), (6, 1, 11), (7, 1, 7), (8, 1, 9), (9, 1, 14), (10, .5, 12), (10.5, .5, 11), (11, 1, 12), (12, 3, 12),
           (16, 1, 16), (17, .5, 14), (17.5, .5, 12), (18, 1, 14), (19, 1, 9), (20, 2, 11), (22, 1, 7), (23, 1, 11), (24, 1, 12), (25, 1, 16), (26, 1, 14), (27, 1, 11), (28, 3.5, 12)]
    p = .40
    n = n_(32 * p + 1)
    x = np.zeros(n)
    faux = {d: rng.normal(0, .16) for d in range(-12, 30)}
    for t_, d_, deg in air:
        for v, g in ((0, 1), (-12, .55), (-5 if deg % 12 in (0, 7) else -8, .45)):
            m = n_(d_ * p * .9)
            t = temps(m)
            pr = 1 - np.exp(-t / .035)
            f = hz(67 + deg + v + faux.get(deg + v, 0)) * (.97 + .03 * pr) * (1 + .004 * gauche(rng, m, 9))
            ph = TAU * np.cumsum(f) / SR
            y = (np.sin(ph) + .12 * np.sin(2 * ph) + .30 * np.sin(3 * ph) + .08 * np.sin(5 * ph)) * pr + .22 * bande(rng.standard_normal(m), 700, 4500) * pr
            pose(x, y * env(m, .012, .05), n_(t_ * p + rng.normal(0, .012)), g, False)
    from son_objets import vole
    return reverb(vole(rng, x, 550), rng, 3.2, .8, .25, 1800)
