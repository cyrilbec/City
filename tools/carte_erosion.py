"""Érosion par l'eau et éboulis sur une grille carrée (numpy), pour tools/carte_relief.py.

Mêmes lois que l'érosion de tools/carte_monde.py, avec le pas en paramètre et des cases tenues à leur hauteur
(eaux, quartiers, abords) : l'eau creuse des vallons qui rejoignent toujours ces cases, sans cuvette fermée.
"""
import heapq
import math

import numpy as np
from scipy import ndimage as ndi

VOIS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def remplir(z, sorties):
    """Comble les cuvettes (inondation par priorité) depuis les cases de sortie et le bord."""
    ny, nx = z.shape
    zz = z.ravel().tolist()
    vu = bytearray(ny * nx)
    bord = sorties.copy()
    bord[0, :] = bord[-1, :] = bord[:, 0] = bord[:, -1] = True
    for i in np.flatnonzero(bord.ravel()).tolist():
        vu[i] = 1
    tas = [(zz[i], i) for i in np.flatnonzero((bord & ndi.binary_dilation(~bord, np.ones((3, 3)))).ravel()).tolist()]
    heapq.heapify(tas)
    push, pop = heapq.heappush, heapq.heappop
    deltas = [di * nx + dj for di, dj in VOIS]
    while tas:
        v, i = pop(tas)
        for d in deltas:
            j = i + d
            if 0 <= j < ny * nx and not vu[j]:
                vu[j] = 1
                if zz[j] <= v:
                    zz[j] = v + 0.01
                push(tas, (zz[j], j))
    return np.array(zz, np.float32).reshape(ny, nx)


def ecoulement(z, pas):
    """Receveur de chaque case (pente la plus forte), distance, cases rangées par profondeur dans l'arbre."""
    ny, nx = z.shape
    idx = np.arange(ny * nx, dtype=np.int64).reshape(ny, nx)
    meilleur, rec, dist = np.zeros((ny, nx), np.float32), idx.copy(), np.full((ny, nx), pas, np.float32)
    zp, ip = np.pad(z, 1, mode="edge"), np.pad(idx, 1, mode="edge")
    for di, dj in VOIS:
        long_ = pas * math.hypot(di, dj)
        pente = (z - zp[1 + di:1 + di + ny, 1 + dj:1 + dj + nx]) / long_
        m = pente > meilleur
        meilleur[m], rec[m], dist[m] = pente[m], ip[1 + di:1 + di + ny, 1 + dj:1 + dj + nx][m], long_
    rec = rec.ravel()
    prof, p = (rec != np.arange(ny * nx)).astype(np.int32), rec.copy()
    while True:
        q = p[p]
        prof = prof + prof[p]
        if np.array_equal(q, p):
            break
        p = q
    ordre = np.argsort(prof, kind="stable")
    return rec, dist.ravel(), ordre, np.searchsorted(prof[ordre], np.arange(prof.max() + 2))


def aire_drainee(rec, ordre, bornes, pas):
    A = np.full(rec.size, pas * pas, np.float64)
    for lv in range(len(bornes) - 2, 0, -1):
        i = ordre[bornes[lv]:bornes[lv + 1]]
        np.add.at(A, rec[i], A[i])
    return A


def eboulis(z, talus, pas, n, libre=None, frac=0.12):
    """La matière au-dessus de la pente « talus » (nombre ou tableau) glisse vers le bas."""
    for _ in range(n):
        dz = np.zeros_like(z)
        for axe in (0, 1):
            d = np.diff(z, axis=axe)
            t = talus if np.isscalar(talus) else (np.minimum(talus[1:], talus[:-1]) if axe == 0 else np.minimum(talus[:, 1:], talus[:, :-1]))
            q = (np.clip(d - t * pas, 0, None) - np.clip(-d - t * pas, 0, None)) * frac
            if axe == 0:
                dz[:-1] += q
                dz[1:] -= q
            else:
                dz[:, :-1] += q
                dz[:, 1:] -= q
        z = z + (dz if libre is None else dz * libre)
    return z


def limiter(z, pas, talus, libre, tours=90):
    """Aucun point ne domine son voisin de plus que le talus : efface les seuils que l'érosion n'a pas eu le temps de faire reculer."""
    z = z.astype(np.float32).copy()
    T = np.broadcast_to(talus, z.shape).astype(np.float32) * pas
    for _ in range(tours):
        m = np.full(z.shape, np.inf, np.float32)
        for di, dj in ((0, 1), (1, 0), (1, 1), (1, -1)):
            d = np.float32((di * di + dj * dj) ** 0.5)
            a = (slice(di, None), slice(max(dj, 0), z.shape[1] + min(dj, 0)))
            b = (slice(0, z.shape[0] - di), slice(max(-dj, 0), z.shape[1] - max(dj, 0)))
            np.minimum(m[a], z[b] + T[a] * d, out=m[a])
            np.minimum(m[b], z[a] + T[b] * d, out=m[b])
        n = np.where(z > m, z + (m - z) * libre, z)
        if float((z - n).max()) < 0.05:
            break
        z = n
    return z


def soulever(z, pas, libre, monte, K, talus, tours=40, refaire=3):
    """Le sol monte de « monte » mètres par tour et l'eau le creuse (loi en racine de l'aire drainée), jusqu'à l'équilibre :
    crêtes, ravines et vallons ramifiés. libre : 0 = tenue (eau, fond de vallée, abords) ; talus : pente que la roche tient."""
    ny, nx = z.shape
    tenue = libre < 0.02
    z = z.astype(np.float32).copy()
    M, L, T = (monte * libre).ravel(), libre.ravel(), np.broadcast_to(talus, z.shape).ravel()
    Kr = np.broadcast_to(K, z.shape).ravel()
    for it in range(tours):
        if it in (tours // 2, tours - 7):
            z = limiter(z, pas, np.broadcast_to(talus, z.shape) * 1.1, libre)
        if it % refaire == 0:
            rec, dist, ordre, bornes = ecoulement(remplir(z, tenue), pas)
            A = aire_drainee(rec, ordre, bornes, pas)
            f = (Kr * L * np.sqrt(A) / dist).astype(np.float32)
            plafond = (T * dist).astype(np.float32)
        v = z.ravel()
        v += M
        for lv in range(1, len(bornes) - 1):
            i = ordre[bornes[lv]:bornes[lv + 1]]
            bas = v[rec[i]]
            n = np.where(bas < v[i], (v[i] + f[i] * bas) / (1 + f[i]), v[i])
            n = np.minimum(n, bas + plafond[i])                      # éboulement : tout le versant d'un coup, de bas en haut
            v[i] += (n - v[i]) * L[i]
        z = v.reshape(ny, nx)
    return z
