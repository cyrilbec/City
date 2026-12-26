"""Socle de la faune (tools/faune) : chemins, mathématiques du squelette, graines. Sans bpy.

Repères Blender : mètres, z en haut, la bête regarde +x, sa gauche est +y, pieds au sol en z = 0.
Unreal (à vérifier au premier import) : cm, x avant, y à droite : (100x, -100y, 100z).
Os : au repos, tous les os ont les axes du monde (tête de l'os -> queue vers +y, roulis 0), comme les armes.
"""
import math
import zlib
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "out" / "faune"
DONNEES = RACINE / "data" / "faune"
IPS = 30


def graine(*cles):
    """Graine fixe et stable d'une session à l'autre (hash() ne l'est pas)."""
    return zlib.crc32("|".join(str(c) for c in cles).encode("utf-8")) & 0x7fffffff


def rng(*cles):
    return np.random.default_rng(graine(*cles))


def unite(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)


def lisse(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def melange(a, b, t):
    t = np.clip(np.asarray(t, float), 0, 1)
    if t.ndim:
        t = t[..., None]
    return np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t


# ------------------------------------------------------------------ rotations (matrices 3x3, degrés)
def rx(a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def ry(a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rz(a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def rot(lacet=0., tangage=0., roulis=0.):
    """lacet : autour de z (vers la gauche) ; tangage : autour de y, positif = nez vers le bas ; roulis : autour de x."""
    return rz(lacet) @ ry(tangage) @ rx(roulis)


def quat(R):
    """(w, x, y, z) d'une matrice de rotation."""
    m = np.asarray(R, float)
    t = m[0, 0] + m[1, 1] + m[2, 2]
    if t > 0:
        s = math.sqrt(t + 1) * 2
        q = (s / 4, (m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s)
    else:
        i = int(np.argmax(np.diag(m)))
        j, k = (i + 1) % 3, (i + 2) % 3
        s = math.sqrt(max(1e-12, 1 + m[i, i] - m[j, j] - m[k, k])) * 2
        q = [0.] * 4
        q[0] = (m[k, j] - m[j, k]) / s
        q[1 + i] = s / 4
        q[1 + j] = (m[j, i] + m[i, j]) / s
        q[1 + k] = (m[k, i] + m[i, k]) / s
    q = np.array(q, float)
    return q / np.linalg.norm(q)


def mat(q):
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def slerp(A, B, t):
    """Entre deux matrices de rotation."""
    if t <= 0:
        return A
    if t >= 1:
        return B
    a, b = quat(A), quat(B)
    d = float(a @ b)
    if d < 0:
        b, d = -b, -d
    if d > .9995:
        q = a + (b - a) * t
    else:
        th = math.acos(min(1, d))
        q = (math.sin((1 - t) * th) * a + math.sin(t * th) * b) / math.sin(th)
    return mat(q / np.linalg.norm(q))


def repere(axe, normale):
    """Repère orthonormé (colonnes : axe, côté, normale)."""
    a = unite(axe)
    n = np.asarray(normale, float)
    n = unite(n - a * (n @ a))
    return np.stack([a, np.cross(n, a), n], 1)


def aligne(a0, n0, a1, n1):
    """Rotation qui porte la direction a0 (normale n0) sur a1 (normale n1)."""
    return repere(a1, n1) @ repere(a0, n0).T


# ------------------------------------------------------------------ squelette et poses
class Squelette:
    """os : [(nom, parent ou None, (x, y, z))], les parents avant les enfants."""

    def __init__(self, os_):
        self.noms = [o[0] for o in os_]
        self.i = {n: k for k, n in enumerate(self.noms)}
        self.parent = [-1 if o[1] is None else self.i[o[1]] for o in os_]
        self.tete = np.array([o[2] for o in os_], float)
        assert all(p < k for k, p in enumerate(self.parent))

    def __len__(self):
        return len(self.noms)


class Pose:
    """Rotations et positions locales ; le monde se recalcule à la demande (os modifiés dans l'ordre parent -> enfant)."""

    def __init__(self, sq):
        self.sq = sq
        n = len(sq)
        self.L = np.tile(np.eye(3), (n, 1, 1))
        self.t = np.zeros((n, 3))

    def monde(self, nom):
        """(R, P) du nom : rotation et position de la tête de l'os dans le repère de l'armature."""
        sq = self.sq
        k = sq.i[nom]
        chaine = []
        while k >= 0:
            chaine.append(k)
            k = sq.parent[k]
        R, P = np.eye(3), np.zeros(3)
        for k in reversed(chaine):
            p = sq.parent[k]
            h = sq.tete[k] - (sq.tete[p] if p >= 0 else 0)
            P = P + R @ (h + self.t[k])
            R = R @ self.L[k]
        return R, P

    def tourne(self, nom, R):
        """Ajoute une rotation locale."""
        k = self.sq.i[nom]
        self.L[k] = self.L[k] @ R

    def oriente(self, nom, R):
        """Impose l'orientation monde."""
        k = self.sq.i[nom]
        p = self.sq.parent[k]
        Rp = self.monde(self.sq.noms[p])[0] if p >= 0 else np.eye(3)
        self.L[k] = Rp.T @ R

    def place(self, nom, P):
        """Impose la position monde de la tête de l'os."""
        sq = self.sq
        k = sq.i[nom]
        p = sq.parent[k]
        if p >= 0:
            Rp, Pp = self.monde(sq.noms[p])
            self.t[k] = Rp.T @ (np.asarray(P) - Pp) - (sq.tete[k] - sq.tete[p])
        else:
            self.t[k] = np.asarray(P) - sq.tete[k]

    def point(self, nom, repos):
        """Position monde d'un point donné au repos, entraîné rigidement par l'os."""
        R, P = self.monde(nom)
        return P + R @ (np.asarray(repos) - self.sq.tete[self.sq.i[nom]])

    def tous(self):
        sq = self.sq
        n = len(sq)
        R, P = np.zeros((n, 3, 3)), np.zeros((n, 3))
        for k in range(n):
            p = sq.parent[k]
            if p < 0:
                R[k], P[k] = self.L[k], sq.tete[k] + self.t[k]
            else:
                R[k] = R[p] @ self.L[k]
                P[k] = P[p] + R[p] @ (sq.tete[k] - sq.tete[p] + self.t[k])
        return R, P


def deux_os(pose, os1, os2, bout_repos, cible, pole):
    """Cinématique inverse de deux os : os1 -> os2 -> bout (point au repos porté par os2). pole : côté où plie le coude."""
    sq = pose.sq
    h1, h2 = sq.tete[sq.i[os1]], sq.tete[sq.i[os2]]
    h3 = np.asarray(bout_repos, float)
    l1, l2 = np.linalg.norm(h2 - h1), np.linalg.norm(h3 - h2)
    A = pose.monde(os1)[1]
    d = np.asarray(cible, float) - A
    D = np.linalg.norm(d)
    d = d / (D + 1e-12)
    D = min(max(D, abs(l1 - l2) * 1.02 + 1e-6), (l1 + l2) * .999)
    a = (l1 * l1 - l2 * l2 + D * D) / (2 * D)
    h = math.sqrt(max(0, l1 * l1 - a * a))
    pole = np.asarray(pole, float)
    w = unite(pole - d * (pole @ d))
    B = A + d * a + w * h
    C = A + d * D
    # plan de flexion au repos : le coude du même côté que dans la pose de repos
    u1, u2 = unite(h2 - h1), unite(h3 - h2)
    dr = unite(h3 - h1)
    wr = (h2 - h1) - dr * ((h2 - h1) @ dr)
    wr = unite(wr) if np.linalg.norm(wr) > 1e-6 else pole
    nr = np.cross(dr, wr)
    n_ = np.cross(d, w)
    pose.oriente(os1, repere(unite(B - A), n_) @ repere(u1, nr).T)
    pose.oriente(os2, repere(unite(C - B), n_) @ repere(u2, nr).T)
    return C


def saccade(t, etapes, duree_tr=.06):
    """Valeur qui saute d'un palier à l'autre (têtes d'oiseaux) ; etapes : [(t, valeur)], t dans 0..1, boucle."""
    n = len(etapes)
    for k in range(n - 1, -1, -1):
        if t >= etapes[k][0]:
            break
    else:
        k = n - 1
    v1 = np.asarray(etapes[k][1], float)
    v0 = np.asarray(etapes[k - 1][1], float)
    u = ((t - etapes[k][0]) % 1.) / duree_tr
    return v0 + (v1 - v0) * lisse(0, 1, u)


def pics(t, centres, largeur):
    """Somme de bosses lisses (0..1) centrées aux instants donnés (cycle de période 1)."""
    v = 0.
    for c in centres:
        d = abs((t - c + .5) % 1. - .5)
        v = max(v, float(lisse(1, 0, d / largeur)))
    return v


def clef(t, points):
    """Interpolation douce entre des clés [(t, valeur)] (valeur : nombre ou vecteur)."""
    if t <= points[0][0]:
        return np.asarray(points[0][1], float)
    for (t0, v0), (t1, v1) in zip(points[:-1], points[1:]):
        if t <= t1:
            u = lisse(0, 1, (t - t0) / max(t1 - t0, 1e-9))
            return np.asarray(v0, float) * (1 - u) + np.asarray(v1, float) * u
    return np.asarray(points[-1][1], float)


class Animation:
    """f(t) -> Pose, t dans [0, 1] ; images : nombre d'intervalles (images + 1 clés) ; evenements : [(image, nom)]."""

    def __init__(self, nom, duree_s, f, boucle=True, evenements=(), vitesse=0., transitions=None):
        self.nom, self.f, self.boucle, self.vitesse = nom, f, boucle, vitesse
        self.images = max(2, int(round(duree_s * IPS)))
        self.duree = self.images / IPS
        self.evenements = sorted((int(round(t * self.images)), n) for t, n in evenements)
        self.transitions = transitions or {}
