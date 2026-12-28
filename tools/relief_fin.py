"""Relief fin de la grande carte : ce que la grille de 6,4 m ne porte pas (bosses, ressauts, bancs de roche), ajouté au moment où le socle fait ses
tuiles de 2 m. Même formule pour le terrain (tools/socle_export.py), les objets posés et la voie (tools/socle_voie.py) : rien ne flotte.

amplitude(monde, champs) -> grille 0..255 enregistrée dans monde.npz (« fin ») : nulle sur les chemins, les maisons, la voie, les rives et les quartiers.
ajout(x, y, h, a, pente, R) -> mètres à ajouter à la hauteur h."""
import functools
import json
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]
N = 1024


def lisse(a, b, x):
    t = np.clip((np.asarray(x, np.float32) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


@functools.lru_cache(None)
def reglages():
    return json.loads((RACINE / "monde" / "commun" / "forets.json").read_text(encoding="utf-8"))["relief_fin"]


@functools.lru_cache(None)
def _tirage(graine):
    return np.random.default_rng(graine).random((N, N), np.float32) * 2 - 1


def bruit(x, y, echelle, graine):
    """Bruit lissé, environ [-1, 1], tourné d'un angle propre à la graine (les octaves ne s'alignent pas)."""
    a = graine * 0.7
    u, v = (x * np.cos(a) + y * np.sin(a)) / echelle + 311.7 * graine, (y * np.cos(a) - x * np.sin(a)) / echelle + 97.3 * graine
    i, j = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
    fu, fv = (u - i).astype(np.float32), (v - j).astype(np.float32)
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    T, i0, j0, i1, j1 = _tirage(4100 + graine), i % N, j % N, (i + 1) % N, (j + 1) % N
    return (T[j0, i0] * (1 - fu) + T[j0, i1] * fu) * (1 - fv) + (T[j1, i0] * (1 - fu) + T[j1, i1] * fu) * fv


def ajout(x, y, h, a, pente):
    x, y, h, a, pente = (np.asarray(q) for q in np.broadcast_arrays(x, y, h, a, pente))
    forme = x.shape
    k = np.flatnonzero(a.ravel() > 0.004)
    res = np.zeros(x.size, np.float32)
    if len(k):
        R = reglages()
        x, y, h, a, p = (q.ravel()[k] for q in (x, y, h, a, pente))
        dz = np.zeros(len(k), np.float32)
        for n, (onde, haut) in enumerate(R["ondes"]):
            b = bruit(x, y, onde, n + 1)
            dz += haut * (0.45 * b + 0.55 * (0.62 - np.abs(b) * 1.9))          # mi-bosses, mi-arêtes
        B = R["bancs"]                                          # pente raide : replats et ressauts, d'épaisseur inégale, interrompus par endroits
        e = B["haut_m"] * (1 + 0.35 * bruit(x, y, 140.0, 7))
        t = (h + 3.4 * bruit(x, y, 55.0, 5) + 1.2 * bruit(x, y, 17.0, 6)) / e
        f = t - np.floor(t)
        marche = (lisse(0.55, 0.97, f) - f) * e
        dz = dz * (R["plat"] + (1 - R["plat"]) * lisse(0.08, 0.5, p)) + marche * B["force"] * lisse(*B["pente"], p) * lisse(-0.35, 0.25, bruit(x, y, 90.0, 8))
        res[k] = dz * a
    return res.reshape(forme)
