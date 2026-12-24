"""Trie les prises de tools/bayou_sons_ia.py sur mesures, les nettoie et écrit les sons du jeu dans assets/sons/bayou/.

    python tools/bayou_sons_tri.py

Les mesures (voix, musique, souffle, saturation, aigus) sont des indices, pas une écoute. Les fichiers remplacés sont gardés dans assets/sons/bayou/synthese_douce/.
Écrit ia_retenus.json (prises gardées et mesures) : bayou_sons.py ne réécrit plus les sons qui y figurent."""
import json
import shutil
import sys
import wave
from pathlib import Path

import numpy as np
from scipy import signal as sg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bayou_sons as B
from son_modeles import db, sonie

SR, D = B.SR, B.D
P, ANCIENS = D / "ia_prises", D / "synthese_douce"

# Prises gardées, choisies sur les mesures PUIS sur leur spectrogramme (les mesures seules laissaient passer du bruit sans chant, ou un sifflet pour un héron).
# Restent en synthèse, aucune prise n'étant convaincante : le pic (pas de roulement), la cigale (souffle à 7 kHz), l'envol (pas de battements nets).
CHOIX = {"nuit": (0, 2), "aube": (2, 0), "jour": (2, 0), "soir": (1, 2), "feuillage": (0, 2), "eau": (0, 1), "clapotis": (2, 3),
         "ouaouaron": (1, 3), "heron": (2,), "chouette": (3, 0), "moqueur": (3, 0, 2), "tourterelle": (0, 3, 1), "cardinal": (2, 3, 0),
         "plouf": (3, 1, 0), "rame": (1,), "pas_herbe": (1, 3), "pas_bois": (2, 0)}
# fond : (son du jeu, sonie visée, passe-haut, passe-bas, débruitage en dB)
FONDS = {"nuit": ("bayou_insectes_nuit_0", -36, 180, 4300, 8.), "aube": ("bayou_aube_0", -35, 220, 5200, 11.), "jour": ("bayou_insectes_jour_0", -36, 220, 6000, 11.),
         "soir": ("bayou_grenouilles_0", -31, 150, 3800, 6.), "feuillage": ("bayou_feuillage_0", -38, 120, 2800, 0.), "eau": ("bayou_eau_0", -36, 120, 4000, 6.),
         "clapotis": ("bayou_clapotis_0", -29, 100, 4500, 6.)}
# cri : (nom du jeu, sonie, passe-haut, passe-bas, durée au plus, ralenti : plus grave et plus long)
CRIS = {"ouaouaron": ("bayou_ouaouaron", -24, 90, 3000, 6., 1.3), "heron": ("bayou_heron", -27, 150, 4000, 4., 1.12), "chouette": ("bayou_chouette", -24, 180, 2500, 8., 1.),
        "moqueur": ("bayou_moqueur", -28, 900, 6500, 6., 1.), "tourterelle": ("bayou_tourterelle", -28, 260, 3000, 6., 1.),
        "cardinal": ("bayou_cardinal", -29, 900, 6000, 5., 1.), "plouf": ("bayou_plouf", -27, 90, 3500, 2., 1.)}
PAS = {"pas_herbe": ("bayou_pas_herbe", -34, 4500), "pas_bois": ("bayou_pas_bois", -32, 4000)}


def lit(p):
    with wave.open(str(p)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768
        return x.reshape(-1, w.getnchannels()).mean(1)


def trames(x, n=2048, pas=1024):
    k = max(1, (len(x) - n) // pas + 1)
    x = np.pad(x, (0, max(0, n - len(x))))
    return np.stack([x[i * pas:i * pas + n] for i in range(k)])


def mesures(x):
    T = trames(x)
    S = np.abs(np.fft.rfft(T * np.hanning(T.shape[1]), axis=1)) ** 2 + 1e-12
    f = np.fft.rfftfreq(T.shape[1], 1 / SR)
    niv = 10 * np.log10((T ** 2).mean(1) + 1e-12)
    calme = niv <= np.percentile(niv, 10)
    # voix : trames sonores périodiques entre 85 et 300 Hz, avec de l'énergie dans la bande des formants
    V = np.fft.irfft(np.abs(np.fft.rfft(T, 4096, axis=1)) ** 2 * ((np.fft.rfftfreq(4096, 1 / SR) > 80) & (np.fft.rfftfreq(4096, 1 / SR) < 3000)), axis=1)
    pic = V[:, SR // 300:SR // 85].max(1) / (V[:, 0] + 1e-12)
    formants = S[:, (f > 400) & (f < 2500)].sum(1) / S.sum(1)
    voix = float(np.mean((pic > .45) & (formants > .15) & (niv > np.percentile(niv, 40))))
    # musique : raies fines et tenues (plus de 1 s au même endroit) entre 100 et 1 500 Hz
    z = (f > 100) & (f < 1500)
    L = S[:, z]
    raie = L > 25 * sg.medfilt(L, (1, 31))
    m = int(SR / 1024)
    tenue = float(np.mean(sg.convolve2d(raie, np.ones((m, 1)) / m, mode="valid").max(1) > .85)) if len(T) > m else 0.
    plat = np.exp(np.log(S[calme]).mean(1)) / S[calme].mean(1)
    souffle = float(np.median(plat) * 10 ** ((np.median(niv[calme]) - 10 * np.log10((x ** 2).mean() + 1e-12)) / 20))
    d = np.abs(np.diff(x))
    return dict(voix=voix, musique=tenue, souffle=souffle, sature=float(np.mean(np.abs(x) > .88)), aigus=float(100 * S[:, f > 6000].sum() / S.sum()),
                saut=float(d.max() / (np.percentile(d, 99.9) + 1e-9)), dyn=float(np.percentile(niv, 98) - np.percentile(niv, 10)), sonie=float(sonie(x)),
                houle=float(np.std(10 * np.log10(sg.fftconvolve((x ** 2), np.ones(SR) / SR, "valid")[::SR // 4] + 1e-10))) if len(x) > 2 * SR else 0.)


def note(m, fond):
    """Plus petit = meilleur."""
    s = 12 * m["voix"] + 10 * m["musique"] + 6 * m["souffle"] + 200 * m["sature"] + m["aigus"] / 15 + max(0., m["saut"] - 6) / 6
    if m["sonie"] < -55:
        s += 20                                          # prise presque muette
    return s + (m["houle"] / 4 if fond else max(0., 25 - m["dyn"]) / 10)


def debruite(x, force):
    """Retire le bruit de fond stationnaire (profil des trames les plus calmes), au plus de `force` dB."""
    _, _, Z = sg.stft(x, SR, nperseg=2048)
    A = np.abs(Z)
    bruit = np.percentile(A, 12, axis=1, keepdims=True)
    G = np.clip(1 - 1.6 * (bruit / (A + 1e-12)) ** 2, db(-force), 1)
    G = sg.savgol_filter(G, 5, 2, axis=1).clip(0, 1)
    return sg.istft(Z * G, SR, nperseg=2048)[1][:len(x)]


def filtre(x, haut, bas=70.):
    x = sg.sosfiltfilt(sg.butter(2, bas, "high", fs=SR, output="sos"), x)
    return sg.sosfiltfilt(sg.butter(2, haut, fs=SR, output="sos"), x)


def retient(x, au_dessus=12.):
    """Retient les pointes qui dépassent le niveau courant de plus de `au_dessus` dB (chocs, clics)."""
    ref = np.sqrt(np.median(trames(x) .__pow__(2).mean(1))) * db(au_dessus) + 1e-9
    e = sg.fftconvolve(np.abs(x), np.hanning(960) / np.hanning(960).sum(), "same")
    g = np.minimum(1, ref / (e + 1e-12))
    g = -sg.fftconvolve(-g, np.hanning(960) / np.hanning(960).sum(), "same")
    return x * np.clip(g, 0, 1)


def raccorde(a, b, f):
    w = np.sin(np.linspace(0, np.pi / 2, f))
    return np.concatenate([a[:-f], a[-f:] * w[::-1] + b[:f] * w, b[f:]])


def boucle(morceaux, f=3 * SR):
    """Enchaîne les prises puis fond la fin dans le début (puissance constante)."""
    y = morceaux[0]
    for m in morceaux[1:]:
        y = raccorde(y, m, f)
    w = np.sin(np.linspace(0, np.pi / 2, f))
    y[:f] = y[:f] * w + y[-f:] * w[::-1]
    return y[:-f]


def evenement(x, maxi):
    """Du premier au dernier son net, avec un peu d'air autour."""
    n = SR // 50
    e = np.sqrt(sg.fftconvolve(x ** 2, np.ones(n) / n, "same").clip(0))
    fort = np.nonzero(e > e.max() * db(-24))[0]
    a = max(0, fort[0] - int(.12 * SR))
    b = min(len(x), fort[-1] + int(.6 * SR), a + int(maxi * SR))
    y = x[a:b].copy()
    i, o = int(.03 * SR), min(int(.5 * SR), len(y) // 3)
    y[:i] *= np.linspace(0, 1, i)
    y[-o:] *= np.linspace(1, 0, o) ** 2
    return y


def pas_isoles(x):
    """Découpe une marche en pas : attaques nettes écartées d'au moins 0,35 s."""
    n = SR // 100
    e = np.sqrt(sg.fftconvolve(x ** 2, np.ones(n) / n, "same").clip(0))
    k, _ = sg.find_peaks(e, distance=int(.35 * SR), prominence=e.max() * .12)
    r = []
    for i in k:
        a = max(0, i - int(.07 * SR))
        y = x[a:a + int(.38 * SR)].copy()
        if len(y) < int(.3 * SR):
            continue
        y[:int(.012 * SR)] *= np.linspace(0, 1, int(.012 * SR))
        y[-int(.14 * SR):] *= np.linspace(1, 0, int(.14 * SR)) ** 2
        r.append(y)
    return r


def ecrit(nom, x, son, is_boucle=False, crete=-9.):
    cible = D / f"{nom}.wav"
    if cible.exists() and not (ANCIENS / cible.name).exists() and nom not in RETENUS:
        shutil.copy2(cible, ANCIENS / cible.name)
    B.ecrit(nom, x, son, is_boucle, crete)


F = D / "ia_retenus.json"
RETENUS = json.loads(F.read_text(encoding="utf-8")) if F.exists() else {}


def prises(nom):
    """Les prises gardées (CHOIX), avec leurs mesures."""
    for k in CHOIX[nom]:
        f = P / f"{nom}_{k}.wav"
        x = lit(f)
        m = mesures(x)
        print(f"  {f.name:20s} " + "  ".join(f"{a} {v:.2f}" for a, v in m.items()))
        yield f.name, x, m


def coups_de_rame(x, nb=3, d=1.8):
    """Les `nb` coups les plus francs d'une prise : fenêtres de `d` secondes autour des bouffées d'eau."""
    n = SR // 3
    e = sg.fftconvolve(x ** 2, np.hanning(n), "same")
    k, _ = sg.find_peaks(e, distance=int(d * SR))
    r = []
    for i in sorted(k[np.argsort(-e[k])][:nb]):
        a = int(np.clip(i - .6 * SR, 0, len(x) - d * SR))
        y = x[a:a + int(d * SR)].copy()
        m, o = int(.25 * SR), int(.8 * SR)
        y[:m] *= np.linspace(0, 1, m) ** 2
        y[-o:] *= np.linspace(1, 0, o) ** 2
        r.append(y)
    return r


def main():
    ANCIENS.mkdir(parents=True, exist_ok=True)
    for f in D.glob("*.wav"):                     # tout l'état actuel, pour revenir en arrière
        if not F.exists() and not (ANCIENS / f.name).exists():
            shutil.copy2(f, ANCIENS / f.name)
    for prise, (nom, son, bas, haut, force) in FONDS.items():
        parts, gardes = [], {}
        for f, x, m in prises(prise):
            if prise == "nuit":                    # grillons trop aigus à 4 800 Hz : descendus vers 3 700
                x = np.interp(np.arange(0, len(x) - 1, 1 / 1.3), np.arange(len(x)), x)
            if force:
                x = debruite(x, force)
            if prise in ("aube", "jour"):          # leur rumeur grave domine les oiseaux : -11 dB sous 1 800 Hz
                x = x - (1 - db(-11)) * sg.sosfiltfilt(sg.butter(2, 1800, fs=SR, output="sos"), x)
            y = retient(filtre(x, haut, bas)[SR // 2:-SR // 2], 9. if prise in ("eau", "clapotis") else 14.)
            parts.append(y * db(-30 - sonie(y)))
            gardes[f] = m
        a = boucle(parts)
        b = np.roll(a, len(a) // 2)              # deuxième voie : la même boucle, prise ailleurs
        ecrit(nom, np.stack([a + .35 * b, .35 * a + b], 1), son, True, -4.)
        RETENUS[nom] = gardes
    for prise, (base, son, bas, haut, maxi, ralenti) in CRIS.items():
        for k, (f, x, m) in enumerate(prises(prise)):
            if ralenti != 1.:
                x = np.interp(np.arange(0, len(x) - 1, 1 / ralenti), np.arange(len(x)), x)
            y = evenement(filtre(debruite(x, 16.), haut, bas), maxi)
            ecrit(f"{base}_{k}", B.echo(y, .2, 1.8), son)
            RETENUS[f"{base}_{k}"] = {f: m}
    for f, x, m in prises("rame"):
        for k, y in enumerate(coups_de_rame(filtre(debruite(x, 8.), 4000, 90.))):
            ecrit(f"bayou_rame_{k}", y, -30)
            RETENUS[f"bayou_rame_{k}"] = {f: m}
    for prise, (base, son, haut) in PAS.items():
        tous = []
        for f, x, m in prises(prise):
            tous += [(y, f) for y in pas_isoles(filtre(debruite(x, 14.), haut, 80.))]
        niv = np.array([sonie(y, True) for y, _ in tous])
        ordre = np.argsort(np.abs(niv - np.median(niv)))[:6]           # les pas les plus réguliers
        for k, i in enumerate(ordre):
            ecrit(f"{base}_{k}", tous[i][0], son)
            RETENUS[f"{base}_{k}"] = {tous[i][1]: {}}
    F.write_text(json.dumps(RETENUS, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
