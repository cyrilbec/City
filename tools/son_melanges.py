"""Trois promenades de 45 s et un avant/après de 40 s, assemblés à partir des WAV livrés (python tools/synthese_sons.py --melanges DOSSIER).
Approximation hors Unreal : chaque source est remise à son niveau réel supposé, placée et déplacée dans la réverbération du lieu."""
import json
import math
from pathlib import Path

import numpy as np

import son_modeles as mod
from son_modeles import SR, Scene, cale, cale_moy, db, env, filtre_fft, n_, niveau_a, sonie, temps
from synthese_sons import S, SORTIE, TEMPS, ecrit, graine, lit, mesure, spectrogramme

DUREE = 45


def src(nom, k=0, L=60, d=None, decal=0.0):
    """Fichier remis à L dB(A) à 1 m ; une boucle est prolongée jusqu'à d secondes."""
    x = lit(SORTIE / f"{nom}_{k}.wav")
    boucle = S[nom][1]
    if x.ndim > 1:
        return x
    x = cale_moy(x, L) if boucle else cale(x, L)
    return np.take(x, np.arange(n_(decal), n_(decal) + n_(d)), mode="wrap") if d else x


def fond(sc, nom, L, k=0, decal=0.0, f_haut=None, e=None):
    x = np.take(lit(SORTIE / f"{nom}_{k}.wav"), np.arange(n_(decal), n_(decal) + sc.n), axis=0, mode="wrap")
    x = x * db(L - niveau_a(x))
    if f_haut:
        x = np.stack([filtre_fft(x[:, c], None, f_haut, 1) for c in (0, 1)], axis=1)
    sc.diffus += x if e is None else x * e[:, None]


def marche(sc, rng, sol, t0, t1, L=54, per=.56):
    t, prec = t0, -1
    while t < t1:
        nb = len(S["pas_" + sol][0])
        k = int(rng.integers(nb))
        k = (k + 1) % nb if k == prec else k
        prec = k
        sc.pose(src("pas_" + sol, k, L + rng.normal(0, 1.2)), n_(t), rng.uniform(-.05, .05), 1.65, 1, None, .5)
        t += per + rng.normal(0, .012)


def passe(sc, nom, k, L, t0, d, v, lat, x0=None, decal=0.0):
    x = src(nom, k, L, d, decal) * env(n_(d), 1.2, 1.2)
    sc.passe(x, n_(t0), -v * d / 2 if x0 is None else x0, v, lat)


def bourbon(rng):
    """21 h, on remonte la rue : porte du bar de funk à gauche, bar de blues plus loin à droite, saxophoniste, cris, voiture au pas."""
    sc = Scene(n_(DUREE), rng, "rue")
    fond(sc, "fond_bourbon_nuit", 80)
    fond(sc, "fond_insectes_nuit", 42)
    t = temps(sc.n)
    for nom, L, x0, y0, lat_ in (("musique_bar_funk", 92, 26, -5.0, 1), ("musique_bar_blues", 88, 62, 5.5, 1), ("salle_bar", 80, 25, -5.0, 1)):
        x = src(nom, 0, L, DUREE)
        px = x0 - 1.35 * t                                           # le long de la rue : devant = +x0, puis derrière
        face = np.clip(1.25 - np.abs(px) / 14, .12, 1)                # la porte ouvre un cône : clair en face, étouffé de biais
        y = x * face + filtre_fft(x, None, 420, 1) * (1 - face) * .7
        d = np.sqrt(px ** 2 + y0 ** 2)
        az = np.arctan2(np.full(sc.n, -y0), px) * -1
        (gl, gr), (rl, rr) = mod.oreilles(az)
        for c, (g, r) in enumerate(((gl, rl), (gr, rr))):
            sc.direct[:, c] += np.interp(t - r, t, y, 0, 0) * g / d
        sc.envoi += sc.g * y / (1 + d / sc.dc)
    sc.pose(src("solo_saxophone", 0, 88, 26, 8) * env(n_(26), 3, 5), n_(17), 1.0, 9)
    passe(sc, "voiture_roulement", 0, 64, 8, 12, 3.2, 4)
    passe(sc, "voiture_moteur", 0, 66, 8, 12, 3.2, 4)
    sc.pose(src("verres_trinquent", 1, 68), n_(6), -.9, 3)
    sc.pose(src("rire", 2, 78), n_(12.5), .8, 6)
    sc.pose(src("velo_sonnette", 0, 76), n_(30), -.3, 7)
    sc.pose(src("applaudissements", 0, 82), n_(38), 1.0, 10)
    marche(sc, rng, "brique", .6, 44, 57)
    return sc.rendu(), -17


def jackson(rng):
    """11 h sur le parvis : cloches de 11 heures au loin dans le dos, fanfare qui se rapproche, calèche, pigeons, moqueur."""
    sc = Scene(n_(DUREE), rng, "place")
    fond(sc, "fond_place_jour", 61)
    fond(sc, "fond_feuillage", 44)
    fond(sc, "fond_insectes_jour", 46)
    sc.pose(src("fontaine", 0, 68, 24) * env(n_(24), .01, 5), 0, -.9, 11)
    for j in range(3):
        sc.pose(src("cloches_heure", 0, 112), n_(1.5 + 4.2 * j), 2.6, 60, .8 if j else 1)
    for i, (inst, L, az) in enumerate((("trompette", 97, .55), ("trombone", 95, .4), ("saxophone", 91, .47), ("souba", 95, .62), ("caisse", 92, .7), ("grosse_caisse", 82, .33))):
        x = src("fanfare_" + inst, 0, L, 31) * env(n_(31), 7, 3.5) * np.interp(np.arange(n_(31)), [0, n_(31)], [.6, 1.25])
        sc.pose(x, n_(14), az, 27)
    passe(sc, "caleche_pas", 0, 76, 19, 17, 2.2, 5.5)
    passe(sc, "caleche_roues", 0, 68, 19, 17, 2.2, 5.5)
    sc.pose(src("mule_ebrouement", 1, 72), n_(28.5), .1, 6)
    for nom, k, L, q, az, d in (("pigeons_roucoulement", 0, 60, 4, -.5, 4), ("pigeons_roucoulement", 3, 60, 13, .9, 5), ("pigeons_envol", 1, 72, 23, -.4, 4), ("moqueur", 2, 74, 8, 1.3, 14), ("moineau", 1, 66, 17, -1.2, 9),
                                ("moineau", 4, 66, 34, .6, 8), ("moqueur", 5, 74, 38, -1.3, 16), ("tramway_cloche", 0, 88, 32, 2.8, 110), ("applaudissements", 0, 86, 43, .5, 26)):
        sc.pose(src(nom, k, L), n_(q), az, d)
    marche(sc, rng, "dalle", .4, 44.3, 57)
    return sc.rendu(), -20


def cour(rng):
    """Crépuscule : rue calme (0 à 22 s), une porte cochère, puis la cour et sa fontaine."""
    rue, dedans = Scene(n_(DUREE), rng, "rue"), Scene(n_(DUREE), rng, "cour")
    t = temps(rue.n)
    e = np.interp(t, [0, 21.5, 23.5, 45], [1, 1, 0, 0])
    fond(rue, "fond_rues", 49, 1, 12)
    fond(rue, "fond_insectes_nuit", 45)
    rue.pose(src("conversation_balcon", 1, 60), n_(4), .9, 9)
    rue.pose(src("tourterelle", 0, 64), n_(12.5), -1.2, 15)
    rue.pose(src("chien_lointain", 1, 74), n_(16.5), 1.8, 25)
    passe(rue, "velo_passage", 0, 54, 8.5, 3, 4.4, 2.5)
    marche(rue, rng, "brique", .5, 21, 54, .6)
    rue.pose(src("porte_bois", 0, 68), n_(20.8), .1, 1.6)
    fond(dedans, "fond_cours", 45)
    fond(dedans, "fond_insectes_nuit", 44)
    fond(dedans, "fond_rues", 34, 1, 40, 500)
    dedans.pose(src("fontaine_cour", 0, 58, 45), 0, -.4, 4.5)
    dedans.pose(src("carillon_vent", 1, 58), n_(29), .8, 7)
    dedans.pose(src("climatiseur_goutte", 1, 52), n_(33), 1.2, 3)
    dedans.pose(src("chat_miaule", 0, 62), n_(36.5), -1.0, 7)
    dedans.pose(src("cloches_quart", 0, 108), n_(38), 2.4, 260)
    marche(dedans, rng, "dalle", 23.2, 30, 55, .64)
    a, b = rue.rendu(), dedans.rendu()
    a[:, :] = a * e[:, None] + .25 * np.stack([filtre_fft(a[:, c], None, 700, 1) for c in (0, 1)], axis=1) * (1 - e[:, None])
    return a + b * np.sqrt(1 - e ** 2)[:, None], -25


def fini(x, lufs):
    x = x * env(len(x), .4, 1.5)[:, None]
    x = x * db(lufs - sonie(x))
    s, p = db(-5), db(-1)
    f = np.abs(x) > s
    x[f] = np.sign(x[f]) * (s + (p - s) * np.tanh((np.abs(x[f]) - s) / (p - s)))
    return x


def avant_apres(chemin, avant):
    """Cinq paires de 4 s + 4 s, à sonie égale : l'ancien puis le nouveau."""
    def tranche(dossier, noms, t0):
        z = np.zeros((n_(4), 2))
        for nom, g in noms:
            x = lit(Path(dossier) / f"{nom}.wav")
            x = x if x.ndim > 1 else np.stack([x, x], axis=1)
            z += db(g) * np.take(x, np.arange(n_(t0), n_(t0) + n_(4)), axis=0, mode="wrap")
        return z
    def pas_(dossier):
        z = np.zeros((n_(4), 2))
        for j in range(7):
            x = lit(Path(dossier) / f"pas_brique_{j}.wav")
            i = n_(.05 + .55 * j)
            m = min(len(x), len(z) - i)
            z[i:i + m] += x[:m, None]
        return z
    orch = [("fanfare_" + i + "_0", 0) for i in ("trompette", "trombone", "saxophone", "souba", "caisse", "grosse_caisse")]
    paires = [lambda d: tranche(d, [("fond_bourbon_nuit_0", 0)], 20), lambda d: tranche(d, orch, 0), lambda d: tranche(d, [("caleche_pas_0", 0), ("caleche_roues_0", -6)], 0), pas_,
              lambda d: tranche(d, [("discussion_groupe_1", 0)], 5)]
    z = []
    for f in paires:
        for d in (avant, SORTIE):
            x = f(d)
            z.append(x * env(len(x), .02, .06)[:, None] * db(-21 - sonie(x)))
    x = np.concatenate(z)
    x *= min(1, db(-1) / np.abs(x).max())
    ecrit(chemin, x)
    spectrogramme(x, "avant / apres : Bourbon, fanfare, caleche, pas, conversation (4 s + 4 s)", chemin.with_suffix(".png"), 1200, 300)


def main(dossier, avant=None):
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    r = {}
    for nom, f in (("promenade_1_bourbon_21h", bourbon), ("promenade_2_jackson_11h", jackson), ("promenade_3_rue_calme_et_cour", cour)):
        x, lufs = f(graine(nom))
        r[nom] = {"niveau_reel_dba": round(niveau_a(x), 1)}
        x = fini(x, lufs)
        ecrit(dossier / f"{nom}.wav", x)
        spectrogramme(x, nom, dossier / f"{nom}.png", 1200, 300)
        r[nom].update(mesure(x, True))
        print("[melange]", nom, r[nom], flush=True)
    if avant:
        avant_apres(dossier / "avant_apres.wav", avant)
    (dossier / "melanges.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
