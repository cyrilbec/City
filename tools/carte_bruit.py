"""Bruit de gradient vectorisé (numpy) pour la carte du monde (tools/carte_monde.py)."""
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np

_FILS = max(1, min(12, (os.cpu_count() or 4) - 2))
_POOL = ThreadPoolExecutor(_FILS)

_R = np.random.default_rng(1984)
_P = np.tile(_R.permutation(512), 2).astype(np.int32)
_ANG = _R.uniform(0, 2 * np.pi, 512).astype(np.float32)
_GX, _GY = np.cos(_ANG), np.sin(_ANG)


def perlin(x, y, graine=0):
    """Bruit dans environ [-1, 1] aux coordonnées x, y (tableaux de même forme)."""
    x, y = np.asarray(x, np.float32), np.asarray(y, np.float32)
    if x.ndim == 0 or x.size < 200_000:
        return _perlin(x, y, graine)
    out = np.empty(x.shape, np.float32)
    n = x.shape[0]
    pas = max(1, n // (_FILS * 4))

    def bloc(i):
        out[i:i + pas] = _perlin(x[i:i + pas], y[i:i + pas], graine)
    list(_POOL.map(bloc, range(0, n, pas)))
    return out


def _perlin(x, y, graine=0):
    x = np.asarray(x, np.float32) + graine * 37.71
    y = np.asarray(y, np.float32) + graine * 11.37
    xi = np.floor(x).astype(np.int32)
    yi = np.floor(y).astype(np.int32)
    xf = x - xi
    yf = y - yi
    xi &= 511
    yi &= 511

    def coin(ix, iy, dx, dy):
        h = _P[_P[ix] + iy] & 511
        return _GX[h] * dx + _GY[h] * dy

    u = xf * xf * xf * (xf * (xf * 6 - 15) + 10)
    v = yf * yf * yf * (yf * (yf * 6 - 15) + 10)
    x1 = (xi + 1) & 511
    y1 = (yi + 1) & 511
    a = coin(xi, yi, xf, yf)
    b = coin(x1, yi, xf - 1, yf)
    a += u * (b - a)
    c = coin(xi, y1, xf, yf - 1)
    d = coin(x1, y1, xf - 1, yf - 1)
    c += u * (d - c)
    a += v * (c - a)
    return a * 1.41


def fbm(x, y, echelle, octaves=5, gain=0.5, graine=0):
    """Somme d'octaves, environ [-1, 1]. echelle : taille (m) de la plus grande bosse."""
    total = np.zeros(np.shape(x), np.float32)
    amp, somme, f = 1.0, 0.0, 1.0 / echelle
    for o in range(octaves):
        total += amp * perlin(x * f, y * f, graine + o * 3)
        somme += amp
        amp *= gain
        f *= 2.03
    return total / somme


def cretes(x, y, echelle, octaves=6, graine=0, aigu=2.0):
    """Multifractale à crêtes, 0..1 : arêtes vives pour les montagnes."""
    total = np.zeros(np.shape(x), np.float32)
    poids = np.ones(np.shape(x), np.float32)
    amp, somme, f = 1.0, 0.0, 1.0 / echelle
    for o in range(octaves):
        n = 1.0 - np.abs(perlin(x * f, y * f, graine + o * 5))
        n = np.clip(n, 0, 1) ** aigu
        total += amp * n * poids
        poids = np.clip(n * 1.8, 0, 1)
        somme += amp
        amp *= 0.52
        f *= 2.07
    return total / somme


def lisse(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)
