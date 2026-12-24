"""Jupe de Camille portée par les os seuls (tissu coupé) : poids sur le bassin, les cuisses et un peu les mollets, essayés hors d'Unreal sur les poses réelles du jeu.

    python tools/robe_base.py <corps.npz> <tube.npy> <repos.json> <poses.json> [--cherche]
Poses : `VC_POSES=1 python unreal/scripts/essai_robe.py poses`. Mesure : surface de peau (jambes, hanches) sortie de la jupe, au-dessus et au-dessous du genou, par mouvement.
Les poids sont dans `unreal/scripts/robe_poids.py`, repris tels quels par `robe.py` (étape `poids2`)."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "unreal" / "scripts"))
from robe_poids import OS, poids as poids1  # noqa: E402


def poids(P, **r):
    return np.array([poids1(*p, r) for p in P])


def matrices(t):
    t = np.asarray(t, float)
    x, y, z, w = t[:, 3:7].T
    R = np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
                  2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], 1).reshape(-1, 3, 3)
    M = np.tile(np.eye(4), (len(t), 1, 1))
    M[:, :3, :3] = R * t[:, 7, None, None]
    M[:, :3, 3] = t[:, :3]
    return M


def peau(V, W, M):
    T = np.tensordot(W, M, (1, 0))
    return np.einsum("nij,nj->ni", T[:, :3, :3], V) + T[:, :3, 3]


class Banc:
    def __init__(self, corps, tube, repos, poses, pas=6):
        from scipy.spatial import cKDTree
        self.arbre = cKDTree
        g = np.load(corps, allow_pickle=True)
        V = g["corps_v"] * [100, -100, 100]
        noms = [str(n) for n in g["noms"]]
        R = json.load(open(repos))["repos"]
        d = json.load(open(poses))
        ind = {n: i for i, n in enumerate(d["os"])}
        W = g["W"]
        bras = sum(W[:, i] for i, n in enumerate(noms) if any(k in n for k in ("arm", "hand", "thumb", "index", "middle", "ring", "pinky", "clavicle", "wrist")))
        ok = (V[:, 2] > 12) & (V[:, 2] < 104) & (bras < 0.05)
        T = g["corps_t"]
        S = np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1) / 2
        aire = np.bincount(T.ravel(), np.repeat(S / 3, 3), len(V))
        garde = [i for i, n in enumerate(noms) if n in ind and n in R]
        self.V, self.aire, self.W = V[ok], aire[ok], W[ok][:, garde]
        self.W = self.W / self.W.sum(1, keepdims=True)
        inv = np.linalg.inv(matrices([R[noms[i]] for i in garde]))
        invj = np.linalg.inv(matrices([R[n] for n in OS]))
        self.cadres = []
        for seg, t, l in d["poses"][::pas]:
            l = np.array(l)
            self.cadres.append((seg, t, peau(self.V, self.W, matrices(l[[ind[noms[i]] for i in garde]]) @ inv), matrices(l[[ind[n] for n in OS]]) @ invj))
        P = np.load(tube) * [100, -100, 100]
        self.n = 80
        self.k = len(P) // self.n
        self.P = P

    def fin(self, P, sub=3):
        """Tube plus serré, avec ses normales extérieures ; dernière rangée = ourlet."""
        G = P.reshape(self.k, self.n, 3)
        G = np.concatenate([G, G[:, :1]], 1)
        a = np.linspace(0, self.k - 1, (self.k - 1) * sub + 1)
        i = np.minimum(a.astype(int), self.k - 2)
        G = G[i] * (1 - (a - i))[:, None, None] + G[i + 1] * (a - i)[:, None, None]
        b = np.linspace(0, self.n, self.n * 2 + 1)[:-1]
        j = np.minimum(b.astype(int), self.n - 1)
        G = G[:, j] * (1 - (b - j))[None, :, None] + G[:, j + 1] * (b - j)[None, :, None]
        N = np.cross(np.roll(G, -1, 1) - np.roll(G, 1, 1), np.gradient(G, axis=0))
        N /= np.linalg.norm(N, axis=2, keepdims=True) + 1e-9
        return G, N

    def mesure(self, retrait=0.0, coupe=66.0, **r):
        """`coupe` : au-dessus, le corps est masqué (voir `corps2` de robe.py) et ne compte pas ; `retrait` : marge exigée (cm)."""
        Wj = poids(self.P, **r)
        G0, N0 = self.fin(self.P)
        signe = np.sign((N0[..., 0] * G0[..., 0]).sum())
        res = {}
        for seg, t, B, M in self.cadres:
            G, N = self.fin(peau(self.P, Wj, M))
            q = G.reshape(-1, 3)
            d, i = self.arbre(q).query(B)
            rang = i // G.shape[1]
            dehors = np.einsum("ij,ij->i", B - q[i], N.reshape(-1, 3)[i]) * signe > -retrait
            dehors &= (rang < G.shape[0] - 1) & (rang > 0) & (d < 40)
            h = self.V[:, 2] >= 47
            dehors &= self.V[:, 2] < coupe
            res.setdefault(seg, []).append((self.aire[dehors & h].sum(), self.aire[dehors & ~h].sum()))
        return {s: np.array(v) for s, v in res.items()}


def affiche(res):
    for s, v in list(res.items()) + [("TOUT", np.concatenate(list(res.values())))]:
        print(f"{s:16} genou et au-dessus : moy {v[:, 0].mean():7.1f} max {v[:, 0].max():7.1f}    dessous : moy {v[:, 1].mean():7.1f} max {v[:, 1].max():7.1f} cm2")


if __name__ == "__main__":
    b = Banc(*sys.argv[1:5])
    affiche(b.mesure())
    if "--cherche" in sys.argv:
        for r in ({"large": 2}, {"large": 7}, {"large": 10}, {"z_haut": 92, "z_bas": 78}, {"z_haut": 100, "z_bas": 88}, {"mollet": 0.4}, {"mollet": 0.95}, {"mollet_haut": 60, "mollet_bas": 42}, {"devant": 0.4}):
            v = np.concatenate(list(b.mesure(**r).values()))
            print(r, "haut", v[:, 0].mean().round(1), v[:, 0].max().round(1), "bas", v[:, 1].mean().round(1), v[:, 1].max().round(1))
