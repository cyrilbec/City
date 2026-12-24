"""Sons d'ambiance fabriqués par synthèse (aucun enregistrement) : WAV 48 kHz 16 bits dans assets/sons/synthese/.

    python tools/synthese_sons.py                  tous les sons (environ 5 min, 6 processus)
    python tools/synthese_sons.py fontaine pas_    seulement ceux dont le nom contient un de ces mots
    python tools/synthese_sons.py --controle DOSSIER [--avant DOSSIER_WAV]    mesures, spectrogrammes PNG, comparaison avec d'anciens WAV
    python tools/synthese_sons.py --melanges DOSSIER [--avant DOSSIER_WAV]    trois promenades de 45 s et un avant/après de 40 s

Modèles : son_modeles.py (propagation, voix, chocs, eau), son_objets.py (pas, calèche, machines, bêtes, cloches), son_musique.py (instruments, airs).
Ici : les fonds, composés comme une prise de son (chaque source en pascals, à sa distance, dans la réverbération du lieu), le catalogue et le contrôle.
Tirages à graine fixe. Les boucles sont fabriquées « sur un cercle » : rien à raccorder ; leurs durées sont premières entre elles.
Les musiques sont des airs originaux, les pistes de musiciens gardent le tempo du jeu (24 temps par clip de 11,667 s, docs/UNREAL.md).
Écrit aussi index.json ({son: [fichiers]}), lu par tools/sons.py, et niveaux.json (niveau réel supposé de chaque son).
"""
import json
import math
import os
import sys
import time
import wave
import zlib
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import son_musique as M
import son_objets as O
from son_modeles import (SR, TAU, Scene, Voix, au_loin, bruit_g, bulles, cale, cale_moy, conversation, db, decroit, env, filtre_fft, filtre_g, gauche, lent, n_,
                         niveau_a, niveau_voix, points, pose, reverb, sonie, temps)

ROOT = Path(__file__).resolve().parent.parent
SORTIE = ROOT / "assets" / "sons" / "synthese"
TEMPS = M.TEMPS


def graine(nom, k=0):
    return np.random.default_rng(zlib.crc32(f"{nom}:{k}".encode()))


# ------------------------------------------------------------------ éléments de fonds
def etire(rng, x, n, fondu=.8):
    """Prolonge une boucle courte sans la répéter à l'identique : morceaux pris à des endroits quelconques, fondus à puissance constante, sur un cercle."""
    if len(x) >= n:
        return x[:n] if len(x) == n else np.roll(x, -int(rng.integers(len(x))))[:n] * 1.0
    y, f, i = np.zeros(n), n_(fondu), 0
    coupes = []
    while i < n - n_(4):
        coupes.append(i)
        i += n_(rng.uniform(4, 9))
    coupes.append(n)
    for a, b in zip(coupes, coupes[1:]):
        m = b - a + f
        d = int(rng.integers(len(x)))
        s = np.take(x, np.arange(d, d + m), mode="wrap")
        w = np.ones(m)
        w[:f] = np.sin(np.pi / 2 * np.arange(f) / f)
        w[-f:] = np.cos(np.pi / 2 * np.arange(f) / f)
        pose(y, s * w, a)
    return y


def ville(sc, L=44):
    """Rumeur lointaine : des centaines de moteurs et de toits, sans rien de distinct ; pente d'environ -5 dB par octave au-dessus de 125 Hz, houle très lente."""
    n = sc.n
    def f(rng):
        x = bruit_g(rng, n, points((22, -14), (50, -2), (90, 0), (250, -8), (500, -15), (1000, -21), (2000, -31), (4000, -44), (10000, -62)))
        y = bruit_g(rng, n, points((200, -14), (500, 0), (1000, -2), (2000, -11), (5000, -30)))
        return cale_moy(x * (1 + .16 * gauche(rng, n, .15)) + .10 * y * (1 + .3 * gauche(rng, n, .3)), L)
    sc.fond(f)


def groupe(sc, rng, az, d, personnes=2, effort=.35, presence=.85, rires=.6, f_haut=None, envoi=1.0, marche=None):
    """Un groupe à une place ; `marche` = (vitesse m/s, distance latérale, instant) : le groupe passe."""
    if marche:
        v, lat, t0 = marche
        duree = 2 * d / abs(v)
        gens = [Voix(rng, None, effort) for _ in range(personnes)]
        t, x = .5, np.zeros(n_(duree))
        while t < duree - 3:
            q = gens[int(rng.integers(personnes))]
            pose(x, cale(q.phrase(rng, rng.uniform(.9, 2.6)), niveau_voix(effort), .5), n_(t), 1, False)
            t += rng.uniform(1.4, 3.4)
        for p in range(personnes):
            per, tp, ch = rng.uniform(.50, .58), rng.uniform(0, .5), rng.choice(["cuir", "basket", "basket", "talon", "sandale"], p=[.25, .25, .2, .12, .18])
            while tp < duree - .6:
                pose(x, cale(O.pas(rng, "brique", ch), {"talon": 60, "cuir": 55, "sandale": 52, "basket": 43}[ch] + rng.normal(0, 1.5)), n_(tp), 1, False)
                tp += per + rng.normal(0, .012)
        sc.passe(x * env(len(x), 1.5, 1.5), n_(t0), -d if v > 0 else d, v, lat, envoi=envoi)
        return
    for i, x, qui in conversation(rng, sc.n, personnes, effort, presence, rires):
        sc.pose(x, i, az + .10 * (qui - personnes / 2), d * (1 + .04 * qui), rng.uniform(.75, 1.0), f_haut, envoi)     # tête tournée ou non


def rumeur(sc, rng, L, voix=48, effort=.5):
    """Foule au-delà de 40 m : beaucoup de voix à la fois, aigus mangés, sans direction nette."""
    banque = [Voix(rng, None, effort + rng.normal(0, .08)).phrase(rng, rng.uniform(1.5, 3)) for _ in range(voix)]
    n = sc.n
    def f(r):
        x = np.zeros(n)
        for _ in range(int(n / SR * voix / 5)):
            y = banque[r.integers(voix)]
            h = r.uniform(.88, 1.14)                                # même phrase, autre voix : hauteur et débit changés
            pose(x, np.interp(np.arange(0, len(y) - 1, h), np.arange(len(y)), y), r.integers(n), r.uniform(.2, 1) ** 1.3)
        x = filtre_g(x, points((100, -8), (400, 0), (1000, -2), (2000, -8), (4000, -19), (9000, -40)))
        r_ = reverb(x, r, 1.1, .9, .03, 2500, True)
        return cale_moy(r_ * (1 + .12 * gauche(r, n, .3)), L)
    sc.fond(f)


def voitures(sc, rng, nb, dmin, vit=6.5, f_haut=None, moto=0.0):
    pas_ = sc.n / SR / max(nb, 1)
    for k in range(nb):
        v = vit * rng.uniform(.75, 1.25) * rng.choice([-1, 1])
        d = min(110 / abs(v), 16)
        x = O.passage(rng, d, abs(v), dmin, rng.random() < moto)
        sc.passe(x * env(len(x), 2, 2), n_((k + rng.uniform(.1, .9)) * pas_), -v * d / 2, v, dmin * rng.uniform(.85, 1.2), 1.0, f_haut, .5)


def pose_objet(sc, rng, f, nb, L, dists, azs=(-math.pi, math.pi), f_haut=None, envoi=1.0):
    """`nb` événements irréguliers (tirage uniforme : ils se groupent d'eux-mêmes), chacun à sa place."""
    for _ in range(nb):
        sc.pose(cale(f(rng), L + rng.normal(0, 3)), rng.integers(sc.n), rng.uniform(*azs), math.exp(rng.uniform(*np.log(dists))), 1.0, f_haut, envoi)


def service(rng):
    return O.tintement(rng)


# ------------------------------------------------------------------ fonds
def fond_place(rng, nuit):
    sc = Scene(n_([79, 83][nuit]), rng, "place")
    ville(sc, 50 if not nuit else 48)
    voitures(sc, rng, 7 if not nuit else 5, 70, 9, 1800, .1)          # rue Decatur, derrière la grille
    rumeur(sc, rng, 50 if not nuit else 56, 40, .45 if not nuit else .58)
    for _ in range(8 if not nuit else 13):
        d = math.exp(rng.uniform(math.log(6), math.log(38)))
        groupe(sc, rng, rng.uniform(-math.pi, math.pi), d, int(rng.integers(2, 5)), rng.uniform(.35, .52) + .12 * nuit, .8, .6 + 1.0 * nuit)
    for k in range(5 if not nuit else 6):
        groupe(sc, rng, 0, rng.uniform(9, 14), int(rng.integers(1, 4)), .4, marche=(rng.uniform(1.0, 1.4) * rng.choice([-1, 1]), rng.uniform(2.5, 7), rng.uniform(0, sc.n / SR)))
    if not nuit:
        pose_objet(sc, rng, O.moineau, 26, 60, (7, 35))
        pose_objet(sc, rng, O.moqueur, 3, 66, (25, 50))
        pose_objet(sc, rng, lambda r: Voix(r, "E", .8).cri(r, "wou" if r.random() < .5 else "he"), 3, 74, (25, 45))
        pose_objet(sc, rng, lambda r: O.velo_passage(r, 0), 2, 50, (4, 9))
    else:
        pose_objet(sc, rng, lambda r: Voix(r, None, .75).rire(r), 7, 72, (8, 30))
        pose_objet(sc, rng, lambda r: Voix(r, None, .85).cri(r), 3, 80, (35, 70))
    return sc.rendu()


def fond_rues(rng, k):
    sc = Scene(n_([71, 89][k]), rng, "rue")
    ville(sc, 43)
    for j, (az, d) in enumerate([((-1.1, 9), (.7, 17), (2.4, 26)), ((1.2, 7.5), (-2.2, 14))][k]):       # climatiseurs aux étages
        sc.pose(cale_moy(etire(rng, O.climatiseur(rng, (j + k) % 3), sc.n), 56), 0, az, d)
    voitures(sc, rng, 2, 4.5, 5.5)
    voitures(sc, rng, 4, 55, 8, 900, .15)                             # carrefour voisin, derrière l'angle
    groupe(sc, rng, .4 + k, 21, 2, .35, .45, .4)
    groupe(sc, rng, -2.6, 32, 3, .45, .6, .8)
    for j in range(4 - k):
        groupe(sc, rng, 0, 16, int(rng.integers(1, 3)), .35, marche=(rng.uniform(1.05, 1.4) * rng.choice([-1, 1]), rng.uniform(2.2, 6), (j + rng.uniform(.1, .8)) * sc.n / SR / 4))
    pose_objet(sc, rng, service, 14, 66, (15, 30), (1.0, 1.7), 3500)   # une cuisine, toujours la même fenêtre
    pose_objet(sc, rng, lambda r: O.porte_bois(r, int(r.integers(3))), 2, 66, (18, 35), f_haut=3000)
    pose_objet(sc, rng, lambda r: O.klaxon(r, int(r.integers(3))), 1, 62, (8, 12))
    pose_objet(sc, rng, lambda r: O.velo_passage(r, 1), 1, 50, (3, 6))
    return sc.rendu()


def fond_bourbon(rng):
    """La nuit rue Bourbon : cinq cents personnes dans une rue de onze mètres. La musique sort des portes (`sorties`), pas d'ici."""
    sc = Scene(n_(101), rng, "rue")
    ville(sc, 54)
    rumeur(sc, rng, 72, 70, .7)
    for _ in range(20):
        d = math.exp(rng.uniform(math.log(3.2), math.log(32)))
        groupe(sc, rng, rng.uniform(-math.pi, math.pi), d, int(rng.integers(2, 6)), rng.uniform(.52, .74), .92, 2.0)
    for k in range(9):
        groupe(sc, rng, 0, rng.uniform(8, 13), int(rng.integers(2, 5)), .6, marche=(rng.uniform(.8, 1.2) * rng.choice([-1, 1]), rng.uniform(1.8, 5), rng.uniform(0, 101)))
    pose_objet(sc, rng, lambda r: Voix(r, None, .8).rire(r), 26, 77, (4, 28))
    pose_objet(sc, rng, lambda r: Voix(r, None, .95).cri(r), 15, 85, (12, 60))
    pose_objet(sc, rng, lambda r: Voix(r, None, .9).cri(r, "he"), 6, 82, (15, 50))
    pose_objet(sc, rng, service, 26, 70, (4, 16))
    pose_objet(sc, rng, lambda r: O.applaudissements(r, 1), 2, 78, (30, 50))
    return sc.rendu()


def fond_cours(rng):
    sc = Scene(n_(67), rng, "cour")
    ville(sc, 37)
    vent_ = O.rafales(rng, sc.n, .12, .07)
    sc.fond(lambda r: cale_moy(O.feuillage(r, sc.n, vent_), 35))
    sc.pose(cale_moy(etire(rng, O.fontaine_cour(rng), sc.n), 52), 0, -.8, 6.5)
    sc.pose(cale_moy(etire(rng, O.climatiseur(rng, 1), sc.n), 52), 0, 2.2, 12)
    t = 0.0
    while t < 66:                                                    # condensat sur la brique
        sc.pose(cale(O.goutte_clim(rng, 0), 46), n_(t), 2.0, 5)
        t += rng.gamma(8, 1.9 / 8)
    pose_objet(sc, rng, service, 7, 62, (14, 20), (.6, .9), 2200)
    groupe(sc, rng, 1.0, 26, 2, .3, .25, .3, 1500)
    pose_objet(sc, rng, lambda r: O.volet_bois(r, 0), 1, 52, (15, 20), f_haut=2500)
    return sc.rendu()


def fond_berge(rng):
    """Mississippi : clapots sur l'enrochement (un train de vagues par sillage), courant, vent, pousseur au loin, ville dans le dos."""
    sc = Scene(n_(73), rng, "berge")
    ville(sc, 44)
    n = sc.n
    v = O.rafales(rng, n, .22, .1)
    sc.fond(lambda r: cale_moy(bruit_g(r, n, points((40, -2), (120, 0), (400, -9), (1500, -18), (6000, -30))) * v ** 1.5, 40))
    for _ in range(150):                                             # chaque vaguelette : paquet d'eau, puis bulles entre les pierres
        d = rng.uniform(.7, 1.9)
        m = n_(d)
        u = np.linspace(0, 1, m)
        e = u ** .5 * (1 - u) ** 1.6 * 2.6
        x = .5 * bruit_g(rng, m, points((80, -8), (250, 0), (700, -3), (2000, -9), (6000, -20))) * e + 1.6 * bulles(rng, m, 900, (.7, 7), .9, np.clip(e, 0, 1))
        i = n_((rng.uniform(0, 73) // 3.7 + rng.normal(.5, .16)) * 3.7)
        sc.pose(cale(x, 57 + rng.normal(0, 3.5)), i, rng.uniform(-1.4, 1.4), rng.uniform(5, 18))
    t = temps(n)
    sc.pose(cale_moy(etire(rng, O.moteur(rng, 1, 6, 27), n) * (1 + .3 * gauche(rng, n, .1)), 79), 0, .5, 420, 1, 260)       # pousseur
    pose_objet(sc, rng, lambda r: O.modes([(310, 1, .12), (560, .7, .08), (940, .5, .05)], .8, r, .002), 5, 64, (14, 30), (.8, 1.4))   # amarre, tôle du quai
    groupe(sc, rng, -2.8, 24, 2, .35, .5, .5)
    return sc.rendu()


def fond_nef(rng):
    """Nef presque vide : ventilation grave, pas sur le marbre, un banc, deux voix basses très loin ; la voûte garde tout cinq secondes."""
    sc = Scene(n_(83), rng, "nef")
    n = sc.n
    sc.fond(lambda r: cale_moy(bruit_g(r, n, points((25, -4), (50, 0), (120, -6), (300, -15), (1000, -27), (4000, -42))) * (1 + .1 * gauche(r, n, .1)), 27))
    for k in range(3):
        t, az, d = rng.uniform(0, 83), rng.uniform(-1.2, 1.2), rng.uniform(14, 32)
        ch = ["cuir", "sandale", "talon"][k]
        for j in range(int(rng.integers(5, 12))):
            sc.pose(cale(O.pas(rng, "marbre", ch), 56), n_(t), az + .03 * j, d)
            t += .6 + rng.normal(0, .015)
    for _ in range(6):
        y = O.grince(rng, rng.uniform(.15, .4), (30, 90), [(260, 1, .02), (520, .7, .014), (980, .4, .008)]) if rng.random() < .5 else O.modes(O.BOIS, .4, rng, .003)
        sc.pose(cale(y, 55), rng.integers(n), rng.uniform(-1.5, 1.5), rng.uniform(8, 30))
    groupe(sc, rng, .6, 25, 2, .12, .35, 0)
    return sc.rendu()


def fond_ville(rng):
    sc = Scene(n_(97), rng, "rue_large")
    ville(sc, 42)
    voitures(sc, rng, 9, 160, 11, 500)
    return sc.rendu()


def insectes_jour(rng):
    """Cigales du début d'après-midi dans les chênes : une trentaine de mâles, à des distances différentes, qui se relaient."""
    sc = Scene(n_(61), rng, "rue_large", .05)
    for k in range(34):
        d = math.exp(rng.uniform(math.log(9), math.log(75)))
        x = cale(O.cigale_seule(rng, int(rng.integers(3)), rng.uniform(9, 24)), 78)
        sc.pose(x, rng.integers(sc.n), rng.uniform(-math.pi, math.pi), d)
    sc.fond(lambda r: cale_moy(O._cymbale(r, sc.n, 5200, np.full(sc.n, 190.) * (1 + .02 * gauche(r, sc.n, 3)), 3) * (.6 + .4 * lent(r, sc.n, .1)), 40))
    return sc.rendu()


def insectes_nuit(rng):
    sc = Scene(n_(59), rng, "rue_large", .08)
    for g, nb, L, dd in (("champs", 9, 58, (5, 30)), ("arbre", 8, 58, (7, 40)), ("katydide", 5, 66, (12, 45))):
        for _ in range(nb):
            sc.pose(cale_moy(O.grillon(rng, sc.n, g), L), rng.integers(sc.n), rng.uniform(-math.pi, math.pi), math.exp(rng.uniform(*np.log(dd))))
    sc.fond(lambda r: cale_moy(bruit_g(r, sc.n, points((2000, -30), (3200, 0), (4600, -3), (6500, -16), (10000, -34))), 34))
    return sc.rendu()


def _diffus(rng, n, f, commun=None):
    sc = Scene(n, rng, "place")
    sc.fond(f)
    return sc.diffus


def fond_feuillage(rng):
    n = n_(53)
    v = O.rafales(rng, n, .15, .10)
    r2 = np.roll(v, n_(.7))
    k = [0]
    def f(r):
        k[0] += 1
        return O.feuillage(r, n, v if k[0] == 1 else .6 * v + .4 * r2)
    return _diffus(rng, n, f)


def vent(rng, k):
    n = n_([47, 41][k])
    v = O.rafales(rng, n, .2 + .1 * k, .13)
    def f(r):                                                        # le vent n'a pas de bruit propre : il fait siffler les arêtes et gronder les volumes
        x = bruit_g(r, n, points((25, -3), (60, 0), (180, -6), (500, -14), (2000, -26), (8000, -42))) * (.35 + .65 * v) ** 1.9
        for f0 in (310, 520):
            y = bruit_g(r, n, points((f0 * .6, -40), (f0 * .92, -6), (f0, 0), (f0 * 1.09, -6), (f0 * 1.7, -40)))
            x += .13 * y * np.clip(v - .35, 0, 1) ** 1.5 * (.5 + .5 * lent(r, n, .7))
        return x + .15 * O.feuillage(r, n, v) * (1 + k)
    return _diffus(rng, n, f)


def pluie(rng, forte):
    n = n_(43 if forte else 37)
    return _diffus(rng, n, lambda r: O.pluie(r, n, forte))


def circulation(rng, k):
    sc = Scene(n_([47, 53][k]), rng, "rue_large")
    ville(sc, 50)
    voitures(sc, rng, 13, 28, 9, 2500, .12)
    return sc.rendu().mean(axis=1)


# ------------------------------------------------------------------ gens, en source ponctuelle (mono)
def _mono(rng, n, evts, boucle=True):
    x = np.zeros(n)
    for i, y, _ in evts:
        pose(x, y, i, rng.uniform(.7, 1), boucle)
    return x


def terrasse(rng, k):
    """Deux ou trois tables : des couples qui causent, le couvert, les verres, une chaise."""
    n = n_([31, 37][k])
    x = np.zeros(n)
    for t in range(2 + k):
        x += _mono(rng, n, conversation(rng, n, int(rng.integers(2, 4)), .38, .75, .8)) * [1, .6, .45][t]
    for _ in range(26 + 6 * k):
        pose(x, cale(O.tintement(rng), 60 + rng.normal(0, 4)), rng.integers(n), 1)
    for _ in range(2):                                               # chaise de fer tirée sur la brique
        d = rng.uniform(.25, .6)
        pose(x, cale(O.grince(rng, d, (90, 260), [(480, 1, .02), (1130, .8, .014), (2250, .5, .008)]), 58), rng.integers(n), 1)
    return reverb(x, rng, .5, .08, .01, 5000, True)


def discussion(rng, k):
    n = n_([23, 29, 31, 37][k])
    return reverb(_mono(rng, n, conversation(rng, n, 2 + k % 3, .38 + .05 * k, .9, .8)), rng, .4, .08, .012, 5000, True)


def conversation_balcon(rng, k):
    d = [6.5, 8, 9.5, 7, 10, 8.5][k]
    gens = [Voix(rng, s, .30) for s in (("F", "M"), ("F", "F"), ("M", "M"))[k % 3]]
    x, t, q = np.zeros(n_(d + 1)), .05, int(rng.integers(2))
    while t < d - 1.2:
        for _ in range(int(rng.integers(1, 3))):
            y = gens[q].phrase(rng, rng.uniform(.9, min(2.6, d - t)))
            pose(x, cale(y, niveau_voix(.3) + rng.normal(0, 1), .5), n_(t), 1, False)
            t += len(y) / SR + rng.uniform(.05, .3)
            if t > d - 1.2:
                break
        q = 1 - q
        t += rng.uniform(.1, .7)
    return reverb(au_loin(x, 12), rng, .8, .25, .012, 4000)


def rire(rng, k):
    x = np.zeros(n_(2.6))
    for j in range([1, 2, 3, 2, 1][k]):
        pose(x, Voix(rng, None, .55).rire(rng), n_(.02 + (rng.uniform(.05, .45) if j else 0)), 1 if j == 0 else rng.uniform(.35, .7), False)
    return reverb(au_loin(x, 15), rng, .8, .25, .012, 4000)


def appel(rng, k):
    return reverb(filtre_g(au_loin(Voix(rng, ["M", "F", "M", "F"][k], .85).cri(rng, "he"), 60), points((200, -4), (900, 0), (2500, -4), (6000, -18))), rng, 1.3, .7, .03, 3000)


def salle(rng, resto, k):
    """Salle entière, micro au milieu : tables à toutes distances dans une petite pièce réverbérante."""
    sc = Scene(n_([[47, 53], [43, 59]][resto][k]), rng, "salle")
    rumeur(sc, rng, 66 if not resto else 57, 30, .55 if not resto else .38)
    for _ in range(8 if not resto else 7):
        groupe(sc, rng, rng.uniform(-math.pi, math.pi), rng.uniform(2, 9), int(rng.integers(2, 5)), .58 if not resto else .36, .85, 1.2 if not resto else .5)
    if resto:
        pose_objet(sc, rng, O.tintement, 55, 64, (1.8, 9))
        pose_objet(sc, rng, lambda r: O.vaisselle_cuisine(r, 0), 4, 66, (7, 10), (1.2, 1.6), 4000)
        pose_objet(sc, rng, lambda r: O.modes(O.BOIS, .4, r, .005), 3, 62, (7, 9), (1.2, 1.6))
    else:
        pose_objet(sc, rng, lambda r: O.verre(r, "glacon"), 60, 58, (1.8, 6))
        pose_objet(sc, rng, lambda r: O.verre_pose(r, int(r.integers(4))), 22, 62, (1.8, 8))
        pose_objet(sc, rng, lambda r: O.verres_trinquent(r, int(r.integers(3))), 5, 66, (2, 8))
        pose_objet(sc, rng, lambda r: O.verre(r, "bouteille"), 10, 66, (2, 5))
    return sc.rendu().mean(axis=1)


# ------------------------------------------------------------------ catalogue
# son -> (fabriques des variantes, boucle, stéréo, niveau réel supposé en dB(A) à la distance de référence du moteur : 6 % de la portée, 1 à 25 m)
S = {}


def v(f, *args):
    return [lambda rng, a=a: f(rng, a) for a in args]


def son(nom, fabriques, boucle, niveau, st=False):
    S[nom] = (fabriques, boucle, st, niveau)


son("fond_place_jour", [lambda r: fond_place(r, 0)], True, 62, True)
son("fond_place_nuit", [lambda r: fond_place(r, 1)], True, 67, True)
son("fond_insectes_jour", [insectes_jour], True, 57, True)
son("fond_insectes_nuit", [insectes_nuit], True, 52, True)
son("fond_feuillage", [fond_feuillage], True, 47, True)
son("fond_nef", [fond_nef], True, 34, True)
son("fond_rues", v(fond_rues, 0, 1), True, 51, True)
son("fond_berge", [fond_berge], True, 53, True)
son("fond_bourbon_nuit", [fond_bourbon], True, 82, True)
son("fond_cours", [fond_cours], True, 44, True)
son("fond_ville", [fond_ville], True, 42, True)
son("cloches_quart", [lambda r: O.carillon(r, [M.hz(76), M.hz(80), M.hz(78), M.hz(71)], .74, 5.0, 6.0)], False, 82)
son("cloches_heure", [lambda r: O.carillon(r, [M.hz(64)], .1, 11.0, 10.0)], False, 86)
son("cloches_angelus", [lambda r: O.carillon(r, [M.hz(69), M.hz(69), M.hz(69), 0, 0] * 3 + [0, M.hz(69)] * 9, 1.35, 8.0, 8.0)], False, 82)
son("fontaine", [O.fontaine], True, 66)
son("fontaine_cour", [O.fontaine_cour], True, 56)
son("pigeons_roucoulement", v(O.roucoulement, 0, 1, 2, 3, 4), False, 56)
son("pigeons_envol", v(O.envol, 0, 1, 2, 3), False, 66)
son("mouette", v(O.mouette, 0, 1, 2), False, 68)
son("moineau", v(O.moineau, *range(6)), False, 60)
son("moqueur", v(O.moqueur, *range(6)), False, 64)
son("tourterelle", v(O.tourterelle, 0, 1, 2), False, 57)
son("cigale_seule", v(O.cigale_seule, 0, 1, 2), False, 68)
son("chien_lointain", v(O.chien_lointain, 0, 1, 2), False, 58)
son("chat_miaule", v(O.chat_miaule, 0, 1), False, 58)
son("caleche_pas", [O.caleche_pas], True, 70)
son("caleche_roues", [O.caleche_roues], True, 62)
son("mule_ebrouement", v(O.ebrouement, 0, 1, 2), False, 67)
son("voiture_moteur", v(O.moteur, 0, 1, 2), True, 58)
son("voiture_roulement", v(O.roulement, 0, 1), True, 60)
son("camion_livraison", v(O.camion, 0, 1), False, 72)
son("moto_lointaine", [lambda r, k=k: reverb(au_loin(O.passage(r, 6, moto=True), 140, 900) * np.sin(np.pi * np.linspace(0, 1, n_(6))) ** 2, r, 1.4, .7, .05, 1500) for k in (0, 1)], False, 58)
son("klaxon_lointain", v(O.klaxon, 0, 1, 2), False, 60)
son("circulation_lointaine", v(circulation, 0, 1), True, 54)
son("sirene_lointaine", v(O.sirene, 0, 1), False, 56)
son("tramway_cloche", [O.tramway], False, 76)
son("tramway_passage", v(O.tramway_passage, 0, 1), False, 72)
son("corne_bateau", v(O.corne, 0, 1, 2), False, 82)
son("natchez_orgue", [M.natchez], False, 76)
son("climatiseur", v(O.climatiseur, 0, 1, 2), True, 57)
son("climatiseur_goutte", v(O.goutte_clim, 0, 1, 2), False, 45)
son("neon", [O.neon], True, 38)
son("drapeau_vent", v(O.drapeau, 0, 1), True, 47)
son("ventilateur", [O.ventilateur], True, 44)
son("terrasse", v(terrasse, 0, 1), True, 64)
son("discussion_groupe", v(discussion, 0, 1, 2, 3), True, 63)
son("salle_bar", v(lambda r, k: salle(r, 0, k), 0, 1), True, 76)
son("salle_restaurant", v(lambda r, k: salle(r, 1, k), 0, 1), True, 68)
son("conversation_balcon", v(conversation_balcon, *range(6)), False, 58)
son("rire", v(rire, *range(5)), False, 68)
son("appel_voix", v(appel, *range(4)), False, 62)
son("applaudissements", v(O.applaudissements, 0, 1), False, 76)
son("verre_pose", v(O.verre_pose, 0, 1, 2, 3), False, 58)
son("verres_trinquent", v(O.verres_trinquent, 0, 1, 2), False, 62)
son("vaisselle_cuisine", v(O.vaisselle_cuisine, 0, 1, 2, 3), False, 66)
son("velo_sonnette", v(O.velo_sonnette, 0, 1, 2), False, 72)
son("velo_passage", v(O.velo_passage, 0, 1), False, 50)
son("diable_livraison", v(O.diable_livraison, 0, 1, 2), False, 72)
son("caisses_posees", v(O.caisses_posees, 0, 1, 2, 3), False, 72)
son("rideau_metal", v(O.rideau_metal, 0, 1, 2), False, 80)
son("volet_bois", v(O.volet_bois, 0, 1, 2, 3), False, 64)
son("porte_bois", v(O.porte_bois, 0, 1, 2), False, 66)
son("porte_clochette", v(O.porte_clochette, 0, 1), False, 62)
son("balai_trottoir", v(O.balai_trottoir, 0, 1, 2), False, 58)
son("jet_eau", v(O.jet_eau, 0, 1), False, 66)
son("carillon_vent", v(O.carillon_vent, 0, 1, 2), False, 56)
son("carnet", v(O.carnet, 0, 1, 2, 3), False, 45)
son("trousseau", v(O.trousseau, 0, 1, 2), False, 58)
for _sol, _nb, _L in (("brique", 10, 54), ("dalle", 8, 55), ("marbre", 8, 60), ("gravillon", 8, 60), ("bois", 8, 60), ("herbe", 8, 45), ("bitume", 8, 51), ("mouille", 8, 57)):
    son("pas_" + _sol, [lambda r, s=_sol: O.pas(r, s) for _ in range(_nb)], False, _L)
son("pluie_legere", [lambda r: pluie(r, False)], True, 55, True)
son("pluie_forte", [lambda r: pluie(r, True)], True, 70, True)
son("pluie_galerie", v(O.pluie_galerie, 0, 1), True, 62)
son("tonnerre", v(O.tonnerre, *range(6)), False, 88)
son("vent", v(vent, 0, 1), True, 54, True)
# musiciens : une piste par instrument (placée sur son musicien), toutes de 96 temps ; niveaux à 8 m pour la fanfare, 3 m pour un soliste
MUSICIENS = ("fanfare_", "solo_")
for _inst, _L in (("trompette", 84), ("trombone", 82), ("saxophone", 78), ("souba", 82), ("caisse", 78), ("grosse_caisse", 74)):
    son("fanfare_" + _inst, [lambda r, i=_inst, a=a: M.piste(r, a, i) for a in ("fanfare_a", "fanfare_b")], True, _L)
son("solo_trompette", [lambda r, a=a: M.piste(r, a, "trompette") for a in ("solo_a", "solo_b")], True, 82)
son("solo_saxophone", [lambda r, a=a: M.piste(r, a, "saxophone_solo") for a in ("solo_a", "solo_b")], True, 80)
son("solo_guitare", [lambda r, a=a: M.piste(r, a, "guitare") for a in ("solo_a", "solo_b")], True, 70)
son("musique_bar_jazz", v(M.bar_jazz, 0, 1), True, 80)
son("musique_bar_blues", v(M.bar_blues, 0, 1), True, 86)
son("musique_bar_funk", [M.bar_funk], True, 92)
son("musique_piano_bar", [M.piano_bar], True, 78)
son("musique_napoleon", [M.quatuor], True, 62)


def cible(L):
    """Niveau numérique (sonie UIT-R BS.1770, comparable à des LUFS) pour un niveau réel L dB(A) : 0,35 dB par dB, pour rester audible au casque.
    Le reste de l'écart naturel est conseillé dans niveaux.json (`gain_naturel_db`)."""
    return -27 + .35 * (L - 60)


def finit(x, boucle, niveau, musique=False):
    """Sans composante continue, sonie visée, crêtes retenues d'au plus 3 dB (sinon le son est baissé) ; début et fin d'une boucle en un passage calme."""
    x = np.asarray(x, float)
    x = x - x.mean(axis=0)
    if not boucle:
        n = len(x)
        x = x * env(n, .0006, min(.03, n / SR / 4))
        utile = np.nonzero(np.abs(x) > np.abs(x).max() * db(-62))[0]
        x = x[:min(utile[-1] + n_(.03), n)]
        r = min(n_(.02), len(x))
        x[-r:] *= .5 + .5 * np.cos(np.pi * np.arange(r) / r)
    x = x * db(cible(niveau) - sonie(x, not boucle))
    plafond, seuil = db(-1.0), db(-5.0)
    x = x * min(1, db(2.0) / np.abs(x).max())
    fort = np.abs(x) > seuil
    x[fort] = np.sign(x[fort]) * (seuil + (plafond - seuil) * np.tanh((np.abs(x[fort]) - seuil) / (plafond - seuil)))
    if boucle and not musique:                                       # la musique reste calée sur le premier temps
        m = x if x.ndim == 1 else np.abs(x).sum(axis=1)
        x = np.roll(x, -int(np.argmin(np.abs(np.diff(m, prepend=m[-1])) + .3 * np.abs(m))), axis=0)
    return x


def ecrit(chemin, x):
    rng = np.random.default_rng(1)
    y = np.clip(np.round(x * 32767 + rng.random(x.shape) - rng.random(x.shape)), -32768, 32767).astype("<i2")
    provisoire = Path(str(chemin) + ".tmp")
    with wave.open(str(provisoire), "wb") as w:
        w.setnchannels(1 if x.ndim == 1 else 2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(y.tobytes())
    for essai in range(20):                                          # jamais de fichier à moitié écrit ; Unreal peut être en train de lire l'ancien
        try:
            os.replace(provisoire, chemin)
            break
        except PermissionError:
            if essai == 19:
                raise
            time.sleep(.5)


def lit(chemin):
    with wave.open(str(chemin), "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768
        return x.reshape(-1, w.getnchannels()) if w.getnchannels() > 1 else x


def un(tache):
    nom, k = tache
    fabs, boucle, st, niveau = S[nom]
    x = fabs[k](graine(nom, k))
    ecrit(SORTIE / f"{nom}_{k}.wav", finit(x, boucle, niveau, nom.startswith(("fanfare_", "solo_", "musique_"))))
    return nom, k


def fabrique(filtres):
    import multiprocessing as mp
    SORTIE.mkdir(parents=True, exist_ok=True)
    index = {nom: [f"synthese/{nom}_{k}.wav" for k in range(len(e[0]))] for nom, e in S.items()}
    taches = [(nom, k) for nom, e in S.items() if not filtres or any(f in nom for f in filtres) for k in range(len(e[0]))]
    taches.sort(key=lambda t: not t[0].startswith(("fond_", "musique_", "salle_")))        # les longs d'abord
    with mp.Pool(min(6, max(len(taches), 1))) as pool:
        for i, (nom, k) in enumerate(pool.imap_unordered(un, taches)):
            print(f"[synthese] {i + 1}/{len(taches)} {nom}_{k}", flush=True)
    (SORTIE / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    niv = {nom: {"niveau_reel_dba": e[3], "sonie_fichier": round(cible(e[3]), 1), "gain_naturel_db": round(.25 * (e[3] - 70), 1)} for nom, e in S.items()}
    (SORTIE / "niveaux.json").write_text(json.dumps(niv, indent=1), encoding="utf-8")


# ------------------------------------------------------------------ contrôle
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
    u = np.clip((S_[np.clip((f / SR * nf).astype(int), 0, nf // 2)] + 95) / 70, 0, 1)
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
    X = np.abs(np.fft.rfft(m)) ** 2
    f = np.fft.rfftfreq(len(m), 1 / SR)
    P = X.sum() + 1e-15
    oct_ = [63 * 2 ** k for k in range(8)]
    niv = [10 * math.log10(X[(f >= c / 2 ** .5) & (f < c * 2 ** .5)].sum() / P + 1e-9) for c in oct_]
    r = {"duree_s": round(len(x) / SR, 2), "sonie": round(sonie(x, not boucle), 1), "crete_db": round(20 * math.log10(np.abs(x).max() + 1e-12), 1),
         "facteur_crete_db": round(20 * math.log10(np.abs(x).max() / (np.sqrt(np.mean(x ** 2)) + 1e-12)), 1), "octaves_63_8k_db": [round(q, 1) for q in niv],
         "pente_db_oct_125_4k": round(float(np.polyfit(range(6), niv[1:7], 1)[0]) - 3.01, 1),       # densité spectrale : bruit rose = -3
         "centre_hz": round(float((f * X).sum() / P)), "continu": round(float(np.abs(x.mean(axis=0)).max()), 5)}
    if boucle:
        d = np.abs(np.diff(x, axis=0))
        r["raccord"] = round(float(np.abs(x[0] - x[-1]).max() / (np.percentile(d, 99.9) + 1e-9)), 2)
        # niveaux par 125 ms dans quatre bandes : dynamique (L10 - L90), modulation, répétition (plus forte autocorrélation des enveloppes entre 2,5 s et la moitié)
        w = n_(.125)
        E = []
        for lo, hi in ((60, 350), (350, 1400), (1400, 4500), (4500, 14000)):
            y = filtre_fft(m, lo, hi) ** 2
            E.append(np.log10(y[:len(y) // w * w].reshape(-1, w).mean(axis=1) + 1e-12))
        y = filtre_g(m, lambda q: np.ones_like(q)) ** 2
        L = 10 * np.log10(y[:len(y) // w * w].reshape(-1, w).mean(axis=1) + 1e-12)
        r["L10_L90_db"] = round(float(np.percentile(L, 90) - np.percentile(L, 10)), 1)
        ac = 0
        for e in E:
            lisse = np.convolve(np.pad(e, 12, "wrap"), np.ones(25) / 25, "valid")
            e = e - lisse                                            # la houle de plus de 3 s n'est pas une répétition
            F = np.abs(np.fft.rfft(e)) ** 2
            a = np.fft.irfft(F, len(e))
            ac = ac + a / (a[0] + 1e-15)
        ac = ac / 4
        r["repetition"] = round(float(ac[20:len(ac) // 2].max()), 2) if len(ac) > 60 else None
        if x.ndim > 1:
            a, b = (np.fft.rfft(x[:len(x) // 8192 * 8192, c].reshape(-1, 8192) * np.hanning(8192)) for c in (0, 1))
            co = np.abs((a * b.conj()).mean(axis=0)) ** 2 / ((np.abs(a) ** 2).mean(axis=0) * (np.abs(b) ** 2).mean(axis=0) + 1e-20)
            fr = np.fft.rfftfreq(8192, 1 / SR)
            r["coherence_g_d_100_500_2k_8k"] = [round(float(co[(fr > c / 1.4) & (fr < c * 1.4)].mean()), 2) for c in (100, 500, 2000, 8000)]
    return r


def _controle_un(t):
    f, boucle, avant = t
    if not f.exists():
        return f.stem, None
    vieux = Path(avant) / f.name if avant else None
    r = {"apres": mesure(lit(f), boucle)}
    if vieux and vieux.exists():
        r["avant"] = mesure(lit(vieux), boucle)
    return f.stem, r


def controle(dossier, avant=None):
    import multiprocessing as mp

    from PIL import Image
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    images, defauts = [], []
    with mp.Pool(6) as pool:
        mesures = dict(pool.map(_controle_un, [(SORTIE / f"{nom}_{k}.wav", e[1], avant) for nom, e in S.items() for k in range(len(e[0]))], chunksize=4))
    for nom, (fabs, boucle, st, niveau) in S.items():
        for k in range(len(fabs)):
            f = SORTIE / f"{nom}_{k}.wav"
            if not mesures[f.stem]:
                defauts.append(f"{f.name} absent")
                continue
            a = mesures[f.stem]["apres"]
            if a["crete_db"] > -.9:
                defauts.append(f"{f.stem} crête {a['crete_db']}")
            if boucle and a["raccord"] > 1.2:
                defauts.append(f"{f.stem} raccord {a['raccord']}")
            if abs(a["sonie"] - cible(niveau)) > 2:
                defauts.append(f"{f.stem} sonie {a['sonie']} au lieu de {cible(niveau):.1f}")
            if boucle and (a["repetition"] or 0) > .3 and not nom.startswith(("fanfare_", "solo_", "musique_", "caleche_pas", "neon", "ventilateur", "voiture_moteur", "climatiseur")):
                defauts.append(f"{f.stem} répétition {a['repetition']}")
            if k == 0:
                images.append(spectrogramme(lit(f), f.stem, None, 560, 180))
    for p in range(math.ceil(len(images) / 12)):
        lot = images[p * 12:(p + 1) * 12]
        im = Image.new("RGB", (lot[0].width * 2, lot[0].height * 6), "black")
        for i, s in enumerate(lot):
            im.paste(s, ((i % 2) * s.width, (i // 2) * s.height))
        im.save(dossier / f"spectro_{p + 1}.png")
    (dossier / "mesures.json").write_text(json.dumps(mesures, indent=1), encoding="utf-8")
    print(f"[controle] {len(mesures)} fichiers, {sum(f.stat().st_size for f in SORTIE.glob('*.wav')) / 1e6:.0f} Mo ; {len(defauts)} défauts")
    for d in defauts:
        print("  -", d)


if __name__ == "__main__":
    args = sys.argv[1:]
    opt = lambda o: args[args.index(o) + 1] if o in args else None
    if "--controle" in args:
        controle(opt("--controle"), opt("--avant"))
    elif "--melanges" in args:
        import son_melanges
        son_melanges.main(opt("--melanges"), opt("--avant"))
    else:
        fabrique(args)
