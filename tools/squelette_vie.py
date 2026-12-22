"""Outils communs des gestes de la vie du quartier (`pose_vie.py`) : squelette des passants en numpy, clips Rocketbox, cinématique inverse, prises des doigts, images, contrôles, FBX.

Repère : mètres, z vers le haut, le personnage regarde vers -y, sa gauche est +x (comme `blender/passants.py`). Tous les calculs portent sur toutes les images d'un clip à la fois :
`R` rotations du monde [image, os, 3, 3], `L` rotations locales, `H` têtes des os [image, os, 3]. Un clip de n intervalles a n + 1 images et la dernière est la copie de la première.
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path += [str(p) for p in (ROOT / "blender", ROOT, ROOT / "tools") if str(p) not in sys.path]

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

PASS = ROOT / "out" / "vieux_carre" / "passants"
FPS = 30
TAU = 2 * math.pi
REFERENCE = {"F": "Business_Female_01", "M": "Business_Male_01"}
A = lambda *v: np.array(v, float)


# ------------------------------------------------------------------ rotations
def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def rot(axe, ang):
    """Matrices de rotation (Rodrigues) : axe [3] ou [f, 3], angle en radians, scalaire ou [f]."""
    axe, ang = unit(axe), np.asarray(ang, float)
    x, y, z = np.moveaxis(np.broadcast_to(axe, np.broadcast_shapes(axe.shape[:-1], ang.shape) + (3,)), -1, 0)
    c, s = np.broadcast_to(np.cos(ang), x.shape), np.broadcast_to(np.sin(ang), x.shape)
    C = 1 - c
    return np.stack([np.stack([c + x * x * C, x * y * C - z * s, x * z * C + y * s], -1), np.stack([y * x * C + z * s, c + y * y * C, y * z * C - x * s], -1),
                     np.stack([z * x * C - y * s, z * y * C + x * s, c + z * z * C], -1)], -2)


def quat(m):
    """[..., 3, 3] -> quaternions (w, x, y, z)."""
    m = np.asarray(m, float)
    t = np.stack([1 + m[..., 0, 0] + m[..., 1, 1] + m[..., 2, 2], 1 + m[..., 0, 0] - m[..., 1, 1] - m[..., 2, 2],
                  1 - m[..., 0, 0] + m[..., 1, 1] - m[..., 2, 2], 1 - m[..., 0, 0] - m[..., 1, 1] + m[..., 2, 2]], -1)
    k = t.argmax(-1)
    a, b, c = m[..., 2, 1] - m[..., 1, 2], m[..., 0, 2] - m[..., 2, 0], m[..., 1, 0] - m[..., 0, 1]
    d, e, f = m[..., 1, 0] + m[..., 0, 1], m[..., 0, 2] + m[..., 2, 0], m[..., 2, 1] + m[..., 1, 2]
    q = np.stack([np.stack([t[..., 0], a, b, c], -1), np.stack([a, t[..., 1], d, e], -1), np.stack([b, d, t[..., 2], f], -1), np.stack([c, e, f, t[..., 3]], -1)], -2)
    return unit(np.take_along_axis(q, k[..., None, None], -2)[..., 0, :])


def mat(q):
    w, x, y, z = np.moveaxis(unit(q), -1, 0)
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1), np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
                     np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)


def melange(a, b, u):
    """Rotations a -> b (matrices), u de 0 à 1 : interpolation sphérique, chemin court. `u` se diffuse sur les premières dimensions."""
    p, q = quat(a), quat(b)
    p, q = np.broadcast_arrays(p, q)
    u = np.asarray(u, float)
    while u.ndim < p.ndim:
        u = u[..., None]
    d = (p * q).sum(-1, keepdims=True)
    q = np.where(d < 0, -q, q)
    d = np.clip(np.abs(d), 0, 1)
    t = np.arccos(d)
    s = np.sin(t)
    pres = s < 1e-4
    s = np.where(pres, 1, s)
    return mat(np.where(pres, p + (q - p) * u, (np.sin((1 - u) * t) * p + np.sin(u * t) * q) / s))


def repere(x, z):
    """Matrices [f, 3, 3] dont la première colonne est `x` et la troisième au plus près de `z`."""
    x = unit(x)
    z = np.broadcast_to(np.asarray(z, float), x.shape)
    z = unit(z - x * (x * z).sum(-1, keepdims=True))
    return np.stack([x, np.cross(z, x), z], -1)


def decompose(m):
    """Lacet, tangage, roulis d'Unreal (FRotator, degrés) d'une rotation écrite dans le repère d'Unreal (gaucher)."""
    x, y, z, w = (lambda q: (q[1], q[2], q[3], q[0]))(quat(m))
    s = z * x - w * y
    yaw = math.degrees(math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))
    if s < -.4999995:
        return -90., yaw, -yaw - 2 * math.degrees(math.atan2(x, w))
    if s > .4999995:
        return 90., yaw, yaw - 2 * math.degrees(math.atan2(x, w))
    return math.degrees(math.asin(2 * s)), yaw, math.degrees(math.atan2(-2 * (w * x + y * z), 1 - 2 * (x * x + y * y)))


# ------------------------------------------------------------------ courbes périodiques
def lisse(v, s):
    """Lissage gaussien circulaire (les n premières images ; la dernière reprend la première)."""
    v = np.asarray(v, float)[:-1]
    n = len(v)
    k = np.minimum(np.arange(n), n - np.arange(n))
    g = np.exp(-.5 * (k / max(s, 1e-6)) ** 2)
    g /= g.sum()
    r = np.real(np.fft.ifft(np.fft.fft(v, axis=0) * np.fft.fft(g).reshape((-1,) + (1,) * (v.ndim - 1)), axis=0))
    return np.concatenate([r, r[:1]])


def courbe(cles, n, duree, s=1.6):
    """Courbe périodique par les clés [(instant s, valeur)] : cubique monotone par composante (plate aux extrêmes, donc départs et arrivées doux), puis lissée."""
    cles = sorted(((c[0] % duree, c[1]) for c in cles), key=lambda c: c[0])
    t = np.array([c[0] for c in cles], float)
    v = np.array([np.atleast_1d(np.asarray(c[1], float)) for c in cles])
    seul = np.ndim(cles[0][1]) == 0
    if len(t) == 1:
        r = np.repeat(v, n + 1, 0)
        return r[:, 0] if seul else r
    T = np.concatenate([t[-2:] - duree, t, t[:2] + duree]) if len(t) > 1 else t
    Y = np.concatenate([v[-2:], v, v[:2]])
    h = np.maximum(np.diff(T), 1e-6)[:, None]
    d = np.diff(Y, axis=0) / h
    w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        m = np.where(d[:-1] * d[1:] > 0, (w1 + w2) / (w1 / d[:-1] + w2 / d[1:]), 0)
    m = np.concatenate([m[:1] * 0, m, m[:1] * 0])
    x = np.arange(n + 1) / n * duree
    x[-1] = 0
    i = np.clip(np.searchsorted(T, x, side="right") - 1, 0, len(T) - 2)
    u = ((x - T[i]) / h[i, 0])[:, None]
    r = (1 + 2 * u) * (1 - u) ** 2 * Y[i] + u * (1 - u) ** 2 * h[i] * m[i] + u * u * (3 - 2 * u) * Y[i + 1] + u * u * (u - 1) * h[i] * m[i + 1]
    r = lisse(r, s) if s else r
    return r[:, 0] if seul else r


def bruit(n, amp, graine, k0=1, k1=6, dim=None):
    """Petit mouvement vivant : somme de sinus à nombre entier de cycles dans le clip."""
    g = np.random.default_rng(graine)
    x = np.arange(n + 1) / n * TAU
    f = lambda: sum(np.sin(k * x + g.uniform(0, TAU)) / k ** .7 * g.uniform(.5, 1) for k in range(k0, k1 + 1))
    r = np.stack([f() for _ in range(dim or 1)], -1)
    r = r / np.abs(r).max(0) * amp
    r[-1] = r[0]
    return r if dim else r[:, 0]


def onde(n, cycles, phase=0.):
    """Sinus de `cycles` périodes entières sur le clip ; phase en tours."""
    r = np.sin(TAU * (np.arange(n + 1) / n * cycles + phase))
    r[-1] = r[0]
    return r


# ------------------------------------------------------------------ squelette
class Squelette:
    def __init__(self, g, cache):
        self.g, self.cache = g, Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        f = self.cache / f"repos_{g}.npz"
        if not f.exists():
            import passants as P
            bpy.ops.wm.read_factory_settings(use_empty=True)
            _, obs, arm, _ = P.import_char(REFERENCE[g])
            rig = P.clean_rig(arm, f"Armature_{g}")
            b = rig.data.bones
            np.savez(f, noms=[x.name for x in b], par=[[y.name for y in b].index(x.parent.name) if x.parent else -1 for x in b],
                     R=[np.array(x.matrix_local.to_3x3()) for x in b], H=[tuple(x.head_local) for x in b])
        d = np.load(f)
        self.noms, self.par = [str(x) for x in d["noms"]], d["par"]
        self.i = {n.replace("Bip01 ", ""): k for k, n in enumerate(self.noms)}
        self.Rr, self.Hr = unit(d["R"].swapaxes(-1, -2)).swapaxes(-1, -2), d["H"]
        self.off = np.array([self.Rr[p].T @ (self.Hr[k] - self.Hr[p]) if p >= 0 else self.Hr[k] for k, p in enumerate(self.par)])
        self.Lr = np.array([self.Rr[p].T @ self.Rr[k] if p >= 0 else self.Rr[k] for k, p in enumerate(self.par)])
        self.base_main = {c: self.Rr[self.i[c + " Hand"]].T @ self._main(self.Hr, c) for c in "RL"}      # axes de la main dans l'os : doigts, côté index, sortie de paume
        self.ck = {}

    def _main(self, H, c):
        s = 1 if c == "L" else -1
        f = unit(H[..., self.i[c + " Finger2"], :] - H[..., self.i[c + " Hand"], :])
        t = unit(H[..., self.i[c + " Finger1"], :] - H[..., self.i[c + " Finger4"], :])
        n = unit(np.cross(f, t) * s)
        return np.stack([f, unit(np.cross(n, f) * s), n], -1)

    def clip(self, nom):
        """(R monde [images, os, 3, 3], bassin [images, 3]) d'un clip de `passants/Animations`, lu une fois puis gardé dans le cache."""
        if nom in self.ck:
            return self.ck[nom]
        f = self.cache / f"{self.g}_{nom}.npz"
        if not f.exists():
            avant = set(bpy.data.objects)
            bpy.ops.import_scene.fbx(filepath=str(PASS / "Animations" / self.g / f"{nom}.fbx"))
            neufs = [o for o in bpy.data.objects if o not in avant]
            a = next(o for o in neufs if o.type == "ARMATURE")
            f0, f1 = (int(round(x)) for x in a.animation_data.action.frame_range)
            R, B = [], []
            pb = [a.pose.bones[n] for n in self.noms]
            for k in range(f0, f1 + 1):
                bpy.context.scene.frame_set(k)
                W = a.matrix_world
                m = np.array([(W @ x.matrix) for x in pb])
                R.append(m[:, :3, :3])
                B.append(m[self.i["Pelvis"], :3, 3])
            R = np.array(R)
            np.savez_compressed(f, R=unit(R.swapaxes(-1, -2)).swapaxes(-1, -2).astype(np.float32), B=np.array(B, np.float32))
            for o in neufs:
                bpy.data.objects.remove(o)
        d = np.load(f)
        R = d["R"].astype(float)
        R = unit(R.swapaxes(-1, -2)).swapaxes(-1, -2)
        self.ck[nom] = (R, d["B"].astype(float))
        return self.ck[nom]


def echant(R, B, t, periode=None):
    """Clip source lu aux instants `t` (en images, fractionnaires). `periode` : clip cyclique de cette longueur."""
    N = len(R)
    if periode:
        t = np.mod(t, periode)
        i, j = np.floor(t).astype(int) % N, (np.floor(t).astype(int) + 1) % N
    else:
        t = np.clip(t, 0, N - 1)
        i = np.minimum(np.floor(t).astype(int), N - 1)
        j = np.minimum(i + 1, N - 1)
    u = t - np.floor(t)
    return melange(R[i], R[j], u[:, None]), B[i] + (B[j] - B[i]) * u[:, None]


class Anim:
    """Un clip en cours de fabrication sur le squelette `sq`."""

    def __init__(self, sq, L, B):
        self.sq, self.L, self.B = sq, L, B
        self.n = len(L) - 1
        self.objet = None                                          # (main, matrices du monde de l'objet)
        self.fk()

    # -------------- fabrication
    @staticmethod
    def de_monde(sq, R, B):
        L = np.empty_like(R)
        for k, p in enumerate(sq.par):
            L[:, k] = np.swapaxes(R[:, p], -1, -2) @ R[:, k] if p >= 0 else sq.Rr[k]
        return Anim(sq, L, B.copy())

    @classmethod
    def base(cls, sq, clip, n, t0=0., pas=1., fondu=24):
        """`n` intervalles du clip à partir de l'image `t0`, refermés sur eux-mêmes : les `fondu` dernières images rejoignent celles qui précèdent `t0`."""
        R, B = sq.clip(clip)
        t = t0 + np.arange(n + 1) * pas
        if t[-1] > len(R) - 1 + 1e-6:
            raise ValueError(f"{sq.g} {clip} : {len(R)} images, il en faut {t[-1]:.0f}")
        a, b = echant(R, B, t)
        fondu = int(min(fondu, t0 / pas)) if t0 else 0
        if fondu:
            c, d = echant(R, B, t[-fondu - 1:] - n * pas)
            u = np.linspace(0, 1, fondu + 1)
            u = u * u * (3 - 2 * u)
            a[-fondu - 1:] = melange(a[-fondu - 1:], c, u[:, None])
            b[-fondu - 1:] += (d - b[-fondu - 1:]) * u[:, None]
        return cls.de_monde(sq, a, b)

    @classmethod
    def fige(cls, sq, clip, n, t=0.):
        """Pose d'un instant, tenue pendant tout le clip."""
        R, B = sq.clip(clip)
        a, b = echant(R, B, np.full(n + 1, float(t)))
        return cls.de_monde(sq, a, b)

    @classmethod
    def cycle(cls, sq, clip, n, tours):
        """Clip cyclique (marche) répété `tours` fois exactement sur n intervalles."""
        R, B = sq.clip(clip)
        a, b = echant(R, B, np.arange(n + 1) * tours * len(R) / n, len(R))
        return cls.de_monde(sq, a, b)

    def copie(self):
        r = Anim(self.sq, self.L.copy(), self.B.copy())
        return r

    # -------------- cinématique directe
    def fk(self):
        sq = self.sq
        R, H = np.empty_like(self.L), np.empty(self.L.shape[:2] + (3,))
        pel = sq.i["Pelvis"]
        for k, p in enumerate(sq.par):
            if p < 0:
                R[:, k], H[:, k] = self.L[:, k], sq.Hr[k]
            else:
                R[:, k] = R[:, p] @ self.L[:, k]
                H[:, k] = self.B if k == pel else H[:, p] + np.einsum("fij,j->fi", R[:, p], sq.off[k])
        self.R, self.H = R, H
        return self

    def h(self, os_):
        return self.H[:, self.sq.i[os_]].copy()

    def r(self, os_):
        return self.R[:, self.sq.i[os_]].copy()

    def pose(self, os_, G):
        """Orientation du monde de l'os."""
        k = self.sq.i[os_]
        self.L[:, k] = np.swapaxes(self.R[:, self.sq.par[k]], -1, -2) @ G
        return self.fk()

    def tourne(self, os_, axe, deg):
        """Rotation ajoutée, axe du monde (ou [f, 3]), degrés (scalaire ou [f])."""
        return self.pose(os_, rot(axe, np.radians(np.broadcast_to(deg, (self.n + 1,)))) @ self.r(os_))

    def melange_os(self, autre, os_, u=1.):
        """Rotations locales de `autre` pour ces os (u de 0 à 1, par image)."""
        u = np.broadcast_to(np.asarray(u, float), (self.n + 1,))
        for o in os_:
            k = self.sq.i[o]
            self.L[:, k] = melange(self.L[:, k], autre.L[:, k], u)
        return self.fk()

    # -------------- buste, tête, regard
    def axes(self, os_="Spine2"):
        """Avant (horizontal) et gauche du corps, d'après l'os du buste."""
        k = self.sq.i[os_]
        av = np.einsum("fij,j->fi", self.R[:, k], self.sq.Rr[k].T @ A(0, -1, 0))
        av[:, 2] = 0
        av = unit(av)
        return av, np.cross(A(0, 0, 1), av)

    def buste(self, penche=0., cote=0., vrille=0., rep=(.25, .4, .35)):
        """Flexion vers l'avant, inclinaison vers sa gauche, rotation vers sa gauche (degrés), réparties sur Spine, Spine1, Spine2. Les cuisses pendent à Spine : appeler `jambes` ensuite."""
        for o, k in zip(("Spine", "Spine1", "Spine2"), rep):
            av, g = self.axes("Pelvis")
            n = np.ones(self.n + 1)
            self.tourne(o, g, penche * k * n)
            self.tourne(o, av, -cote * k * n)
            self.tourne(o, A(0, 0, 1), vrille * k * n)
        return self

    def face(self):
        k = self.sq.i["Head"]
        return np.einsum("fij,j->fi", self.R[:, k], self.sq.Rr[k].T @ A(0, -1, 0))

    def tete(self, haut=0., gauche=0., penche=0., rep=(.4, .6)):
        """Lever le menton, tourner vers sa gauche, incliner vers son épaule gauche (degrés), répartis sur le cou et la tête."""
        n = np.ones(self.n + 1)
        for o, k in zip(("Neck", "Head"), rep):
            f = self.face()
            f[:, 2] = 0
            f = unit(f)
            g = np.cross(A(0, 0, 1), f)
            self.tourne(o, g, -haut * k * n)
            self.tourne(o, f, -penche * k * n)
            self.tourne(o, A(0, 0, 1), gauche * k * n)
        return self

    def regarde(self, cible, u=1., rep=(.45, .55), yeux=True, maxi=65., reste=0.):
        """Tourne cou et tête (puis les yeux) vers les points `cible` ; `u` : part du chemin (par image). `reste` : degrés laissés aux yeux."""
        u = np.broadcast_to(np.asarray(u, float), (self.n + 1,))
        cible = np.broadcast_to(np.asarray(cible, float), (self.n + 1, 3))
        oeil = lambda: (self.h("REye") + self.h("LEye")) / 2
        av, _ = self.axes("Spine2")
        d = unit(cible - oeil())
        lac = np.arctan2(np.cross(av, d)[:, 2], (av[:, :2] * d[:, :2]).sum(-1))
        lac = np.clip(lac, -math.radians(maxi), math.radians(maxi))
        tan = np.arcsin(np.clip(d[:, 2], -1, 1))
        tan = tan - np.sign(tan) * np.minimum(np.abs(tan), math.radians(reste))
        lac = lac - np.sign(lac) * np.minimum(np.abs(lac), math.radians(reste))
        f = self.face()
        lf = np.arctan2(np.cross(av, f)[:, 2], (av[:, :2] * f[:, :2]).sum(-1))
        tf = np.arcsin(np.clip(f[:, 2], -1, 1))
        self.tete(np.degrees((tan - tf) * u), np.degrees((lac - lf) * u), 0., rep)
        if yeux:
            self.yeux(cible, u)
        return self

    def yeux(self, cible, u=1., maxi=22.):
        u = np.broadcast_to(np.asarray(u, float), (self.n + 1,))
        for o in ("REye", "LEye"):
            x = self.r(o)[:, :, 0]
            f = self.face()
            d = unit(np.broadcast_to(cible, x.shape) - self.h(o))
            a = np.arccos(np.clip((f * d).sum(-1), -1, 1))
            w = np.where(a > 1e-4, np.minimum(1, math.radians(maxi) / np.maximum(a, 1e-4)), 1)
            d = unit(f + (d - f) * w[:, None])
            d = unit(x + (d - x) * u[:, None])
            ax = np.cross(x, d)
            self.pose(o, rot(ax, np.arcsin(np.clip(np.linalg.norm(ax, axis=-1), 0, 1))) @ self.r(o))
        return self

    def machoire(self, deg):
        _, g = self.axes("Head")
        return self.tourne("MJaw", g, deg)

    def respire(self, cycles, amp=1.):
        """Respiration : la poitrine se soulève, les épaules suivent, le cou compense."""
        s = onde(self.n, cycles) * amp
        _, g = self.axes()
        self.tourne("Spine1", g, -.5 * s)
        self.tourne("Spine2", g, -.8 * s)
        self.tourne("Neck", g, 1.1 * s)
        for c, k in (("L", 1), ("R", -1)):
            av, _ = self.axes()
            self.tourne(c + " Clavicle", av, -k * .9 * onde(self.n, cycles, -.05) * amp)
        return self

    # -------------- jambes
    def appuis(self):
        """Chevilles et orientations des pieds, telles quelles."""
        return {c: (self.h(c + " Foot"), self.r(c + " Foot")) for c in "LR"}

    def jambes(self, pieds, genou=None):
        """Cinématique inverse des deux jambes : `pieds` = {côté: (cheville [f, 3], orientation [f, 3, 3])}. Le genou part vers la pointe du pied (ou `genou` = {côté: direction})."""
        sq = self.sq
        for c, (W, G) in pieds.items():
            W, G = np.broadcast_to(W, (self.n + 1, 3)), np.broadcast_to(G, (self.n + 1, 3, 3))
            S = self.h(c + " Thigh")
            a, b = np.linalg.norm(sq.off[sq.i[c + " Calf"]]), np.linalg.norm(sq.off[sq.i[c + " Foot"]])
            d = W - S
            D = np.linalg.norm(d, axis=-1)
            self.tendu = max(getattr(self, "tendu", 0), float((D / (a + b)).max()))
            D = np.minimum(D, (a + b) * .9995)
            u = unit(d)
            if genou and c in genou:
                v = np.broadcast_to(np.asarray(genou[c], float), u.shape)
            else:
                v = np.einsum("fij,j->fi", G, sq.Rr[sq.i[c + " Foot"]].T @ unit(sq.Hr[sq.i[c + " Toe0"]] - sq.Hr[sq.i[c + " Foot"]]))
                v = v * A(1, 1, 0)
            v = unit(v - u * (u * v).sum(-1, keepdims=True))
            x = (a * a - b * b + D * D) / (2 * D)
            hh = np.sqrt(np.maximum(a * a - x * x, 0))
            K = S + u * x[:, None] + v * hh[:, None]
            z = np.cross(u, v)
            self.pose(c + " Thigh", repere(K - S, z))
            self.pose(c + " Calf", repere(W - K, z))
            self.pose(c + " Foot", G)
        return self

    def pied(self, c, x, y, cap=0., talon=0., pointe=0., z=0., ref=None):
        """Pied posé au sol à (x, y) (cheville), ouvert de `cap` degrés vers l'extérieur. `talon` : degrés dont le talon se lève, en pivot sur l'avant du pied (les orteils restent à plat :
        voir `orteils`) ; `pointe` : degrés dont l'avant se lève, en pivot sur le talon ; `z` : pied en l'air. Rend (cheville, orientation)."""
        sq, un = self.sq, np.ones(self.n + 1)
        R0, zc = ref if ref is not None else (sq.Rr[sq.i[c + " Foot"]], sq.Hr[sq.i[c + " Foot"]][2])
        s = 1 if c == "L" else -1
        av0 = R0 @ sq.Rr[sq.i[c + " Foot"]].T @ (sq.Hr[sq.i[c + " Toe0"]] - sq.Hr[sq.i[c + " Foot"]])      # cheville -> avant du pied, pose de référence
        cap0 = math.atan2(av0[0], -av0[1])
        Rz = rot(A(0, 0, 1), np.radians(np.asarray(cap, float) * s * un) - cap0)
        dev = np.einsum("fij,j->fi", Rz, av0)
        lat = np.cross(A(0, 0, 1), unit(dev * A(1, 1, 0)))
        W = np.stack([x * un, y * un, zc * un], -1)
        R1 = Rz @ R0
        for ang, piv in ((np.asarray(talon, float) * un, W + dev * A(1, 1, 0) - A(0, 0, zc)), (-np.asarray(pointe, float) * un, W - unit(dev * A(1, 1, 0)) * .045 - A(0, 0, zc))):
            Q = rot(lat, np.radians(ang))
            W = piv + np.einsum("fij,fj->fi", Q, W - piv)
            R1 = Q @ R1
        W = W + np.stack([0 * un, 0 * un, z * un], -1)
        return W, R1

    def orteils(self, c, talon):
        """Les orteils restent à plat quand le talon se lève."""
        k = self.sq.i[c + " Toe0"]
        t = np.broadcast_to(np.asarray(talon, float), (self.n + 1,))
        self.L[:, k] = self.L[:, k] @ rot(A(0, 0, 1), np.radians(-t * self.signe_orteil(c)))
        return self.fk()

    def signe_orteil(self, c):
        z = self.sq.Rr[self.sq.i[c + " Toe0"]][:, 2]                 # axe de flexion au repos ; `lat` (gauche du pied) est à l'opposé ou dans le même sens
        return 1. if z[0] > 0 else -1.

    # -------------- bras
    def bras(self, c, W, M, coude, u=1., epaule=1., torsion=.5):
        """Pose un bras : poignet `W` [f, 3], main `M` [f, 3, 3] (colonnes : doigts, côté de l'index, sortie de la paume), `coude` : direction vers laquelle part le coude. `u` : part du geste
        (0 : le bras garde le mouvement du clip de base ; mélange des rotations). L'épaule monte et avance avec le bras ; la moitié de la torsion du poignet passe dans l'avant-bras."""
        sq, n = self.sq, self.n + 1
        W, M, coude = np.broadcast_to(W, (n, 3)), np.broadcast_to(M, (n, 3, 3)), np.broadcast_to(np.asarray(coude, float), (n, 3))
        s = 1 if c == "L" else -1
        noms = [f"{c} {x}" for x in ("Clavicle", "UpperArm", "Forearm", "Hand")]
        avant = {o: self.L[:, sq.i[o]].copy() for o in noms}
        a, b = np.linalg.norm(sq.off[sq.i[c + " Forearm"]]), np.linalg.norm(sq.off[sq.i[c + " Hand"]])
        if epaule:
            av, g = self.axes()
            d = unit(W - self.h(c + " UpperArm"))
            loin = np.clip(np.linalg.norm(W - self.h(c + " UpperArm"), axis=-1) / (a + b), 0, 1)
            el = np.degrees(np.arcsin(np.clip(d[:, 2], -1, 1)))
            monte = np.clip((el + 25) * .28, 0, 24) * loin * epaule
            avance = np.clip((d * av).sum(-1), -.4, 1) * loin ** 3 * 9 * epaule
            self.tourne(c + " Clavicle", av, -s * monte)
            self.tourne(c + " Clavicle", A(0, 0, 1), -s * avance)
        S = self.h(c + " UpperArm")
        d = W - S
        D0 = np.linalg.norm(d, axis=-1)
        D = np.minimum(D0, (a + b) * .998)
        self.portee = max(getattr(self, "portee", 0), float(((D0 - D) * np.broadcast_to(u, (n,))).max()))
        q = unit(d)
        v = unit(coude - q * (q * coude).sum(-1, keepdims=True))
        x = (a * a - b * b + D * D) / (2 * D)
        E_ = S + q * x[:, None] + v * np.sqrt(np.maximum(a * a - x * x, 0))[:, None]
        W2 = S + q * D[:, None]
        z = np.cross(q, v)
        self.pose(c + " UpperArm", repere(E_ - S, z))
        F = repere(W2 - E_, z)
        Gm = M @ sq.base_main[c].T
        loc = sq.Lr[sq.i[c + " Hand"]]                               # torsion de la main par rapport au repos, autour de l'avant-bras
        dq = quat(np.swapaxes(F, -1, -2) @ Gm @ loc.T)
        dq = np.where(dq[:, :1] < 0, -dq, dq)
        tw = 2 * np.arctan2(dq[:, 1], dq[:, 0])
        tw = np.unwrap(tw)
        self.torsion = max(getattr(self, "torsion", 0), float(np.degrees(np.abs(tw * np.broadcast_to(u, (n,)))).max()))
        self.pose(c + " Forearm", F @ rot(A(1, 0, 0), tw * torsion))
        self.pose(c + " Hand", Gm)
        u = np.broadcast_to(np.asarray(u, float), (n,))
        if (u < 1).any():
            for o in noms:
                k = sq.i[o]
                self.L[:, k] = melange(avant[o], self.L[:, k], u)
            self.fk()
        return self

    def main(self, c):
        """Axes de la main (doigts, index, paume) dans le monde."""
        return self.r(c + " Hand") @ self.sq.base_main[c]

    def doigts(self, c, prise, u=1.):
        """Applique une prise (rotations locales des 15 phalanges, [15, 3, 3] ou [f, 15, 3, 3])."""
        u = np.broadcast_to(np.asarray(u, float), (self.n + 1,))
        for j, o in enumerate(DOIGTS):
            k = self.sq.i[f"{c} {o}"]
            self.L[:, k] = melange(self.L[:, k], prise[..., j, :, :], u)
        return self.fk()


DOIGTS = [f"Finger{k}{j}" for k in range(5) for j in ("", "1", "2")]


def plis(sq, c, angles, ecart=(0, 0, 0, 0), pouce=((0, 0, 0), (0, 0), 0)):
    """Prise par angles : `angles` = quatre triplets (index à auriculaire), degrés depuis la main ouverte ; `ecart` : écartement de chaque doigt vers l'index ;
    `pouce` : ((rotation autour des axes doigts, index, paume), (plis des deux dernières phalanges), pli de base)."""
    r = np.array([sq.Lr[sq.i[f"{c} {o}"]] for o in DOIGTS])
    B = sq.base_main[c]
    s = 1 if c == "L" else -1
    if not isinstance(angles[0], (tuple, list)):
        angles = [angles] * 4
    for k in range(4):
        r[3 + 3 * k] = rot(B[:, 2], math.radians(ecart[k] * s)) @ r[3 + 3 * k]
        for j in range(3):
            r[3 + 3 * k + j] = r[3 + 3 * k + j] @ rot(A(0, 0, 1), math.radians(angles[k][j]))
    g, p, p0 = pouce
    for ax, d in zip(range(3), g):
        r[0] = rot(B[:, ax], math.radians(d * s)) @ r[0]
    r[0] = r[0] @ rot(A(0, 0, 1), math.radians(p0))
    for j, d in enumerate(p, 1):
        r[j] = r[j] @ rot(A(0, 0, 1), math.radians(d))
    return r


class Main3:
    """Main seule, dans le repère de l'os de la main : positions des phalanges pour une prise donnée."""

    def __init__(self, sq, c):
        self.sq, self.c = sq, c
        self.o = [sq.off[sq.i[f"{c} {o}"]] for o in DOIGTS]
        self.bout = [(.026 if k == 0 else .021) * (.93 if sq.g == "F" else 1) for k in range(5)]
        self.rayon = [.0095, .008, .0082, .0078, .0068] if sq.g == "M" else [.0085, .0068, .007, .0066, .0058]

    def points(self, prise, k):
        """Tête des trois phalanges et bout du doigt k (0 : pouce)."""
        R, p, pts = np.eye(3), np.zeros(3), []
        for j in range(3):
            p = p + R @ self.o[3 * k + j]
            R = R @ prise[3 * k + j]
            pts.append(p)
        return pts + [p + R[:, 0] * self.bout[k]]


def ferme(sq, c, objet, Mo, ouvert, maxi=(80, 100, 65), doigts_=(1, 2, 3, 4), pouce=None, jeu=.0005, plein=True):
    """Referme les doigts sur un objet : `objet` = BVHTree dans son repère, `Mo` [4, 4] sa place dans l'os de la main. Chaque phalange se plie par petits pas, de la base au bout, jusqu'à
    toucher la surface à l'épaisseur du doigt près. `pouce` : point de l'objet (repère de la main) où va la pulpe. `plein` : l'objet est un volume fermé. Rend la prise et l'écart de chaque doigt à la surface (mm)."""
    m3, r = Main3(sq, c), ouvert.copy()
    I = np.linalg.inv(Mo)

    def dist(p):
        q = Vector((I[:3, :3] @ p + I[:3, 3]).tolist())
        pr, nor, _, d = objet.find_nearest(q)
        if pr is None:
            return 1.
        return -d if plein and (q - pr).dot(nor) < 0 and d < .05 else d

    def libre(k, j):
        """Plus petite distance (moins l'épaisseur) des phalanges à partir de la j-ième."""
        P = m3.points(r, k)
        return min(dist(P[i] + (P[i + 1] - P[i]) * t) for i in range(j, 3) for t in (.35, .7, 1.)) - m3.rayon[k]
    ecarts = {}
    for k in doigts_:
        pas = [0., 0., 0.]
        for tour in range(3):
            for j, m in enumerate(maxi):
                for _ in range(200):
                    if pas[j] >= m * (tour + 1) / 3 or libre(k, j) <= jeu:
                        break
                    r[3 * k + j] = r[3 * k + j] @ rot(A(0, 0, 1), math.radians(1.))
                    pas[j] += 1
                    if libre(k, j) < -jeu * 2:                       # trop loin : un pas en arrière
                        r[3 * k + j] = r[3 * k + j] @ rot(A(0, 0, 1), math.radians(-1.))
                        break
        ecarts[k] = round(1000 * libre(k, 0), 1)
    if pouce is not None:
        cible = np.asarray(pouce, float)
        for _ in range(40):
            for j, part, lim in ((2, .3, 60), (1, .4, 45), (0, .8, 60)):
                P = m3.points(r, 0)
                bout = P[3]
                a, b = unit(bout - P[j]), unit(cible - P[j])
                ax = np.cross(a, b)
                R = np.eye(3)
                for i in range(j):
                    R = R @ r[i]
                loc = R.T @ ax                                     # axe dans le repère du parent
                an = math.asin(min(1, np.linalg.norm(ax))) * part
                if j:                                                # phalanges : pli seul (axe z)
                    z = (R @ r[j])[:, 2]
                    an = an * float(unit(ax) @ z)
                    n = r[j] @ rot(A(0, 0, 1), an)
                    pl = math.degrees(2 * math.atan2(quat(n)[3], quat(n)[0]))
                    pl = (pl + 180) % 360 - 180
                    if -15 < pl < lim:
                        r[j] = n
                else:
                    r[0] = rot(loc, an) @ r[0]
        ecarts[0] = round(1000 * float(np.linalg.norm(m3.points(r, 0)[3] - cible)), 1)
    return r, ecarts


# ------------------------------------------------------------------ personnage habillé : images et contrôles
class Acteur:
    """Personnage de la foule (`Personnages/<nom>/SK_<nom>_v<q>.fbx`) mis dans la pose d'une image d'un clip."""

    def __init__(self, nom, var, x=0.):
        avant = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(PASS / f"Personnages/{nom}/SK_{nom}_v{var}.fbx"))
        neufs = [o for o in bpy.data.objects if o not in avant]
        self.arm = next(o for o in neufs if o.type == "ARMATURE")
        if self.arm.animation_data:
            self.arm.animation_data_clear()
        self.mail = [o for o in neufs if o.type == "MESH"]
        bpy.context.view_layer.objects.active = self.arm                 # os relié à son parent : Blender ignorerait la translation du bassin (cas du squelette F)
        bpy.ops.object.mode_set(mode="EDIT")
        for e in self.arm.data.edit_bones:
            e.use_connect = False
        bpy.ops.object.mode_set(mode="OBJECT")
        self.nom, self.dx = nom, x
        self.arm.location.x += x
        for b in self.arm.pose.bones:
            b.rotation_mode = "QUATERNION"
        bpy.context.view_layer.update()

    def met(self, an, f):
        """Rotations du clip, longueurs du personnage, comme dans Unreal."""
        W = self.arm.matrix_world
        s = W.to_scale().x
        for b in self.arm.pose.bones:
            k = an.sq.i.get(b.name.replace("Bip01 ", ""))
            if k is None or b.name == "root":
                continue
            rl = b.parent.bone.matrix_local.inverted() @ b.bone.matrix_local if b.parent else b.bone.matrix_local
            L = Matrix(an.L[f, k].tolist()).to_4x4()
            b.matrix_basis = (rl.to_quaternion().to_matrix().to_4x4().inverted() @ L)
            if b.name == "Bip01 Pelvis":
                p = Vector(an.B[f].tolist()) / s
                b.location = rl.to_3x3().normalized().inverted() @ (b.parent.bone.matrix_local.inverted() @ p - rl.translation) if b.parent else b.location
        bpy.context.view_layer.update()

    def P(self, os_):
        return self.arm.matrix_world @ self.arm.pose.bones["Bip01 " + os_].head

    def surface(self):
        """Sommets du monde, faces et groupe dominant de chaque sommet."""
        dg = bpy.context.evaluated_depsgraph_get()
        S, F, N = [], [], []
        for o in self.mail:
            if not hasattr(self, "chef"):
                noms = {g.index: g.name for g in o.vertex_groups}
                self.chef = [noms.get(max(v.groups, key=lambda g: g.weight).group, "") if len(v.groups) else "" for v in o.data.vertices]
            m = o.evaluated_get(dg).to_mesh()
            S += [o.matrix_world @ v.co for v in m.vertices]
            F += [tuple(p.vertices) for p in m.polygons]
            N += self.chef
            break
        return S, F, N


def scene():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 8
    sc.view_settings.view_transform = "Standard"
    w = sc.world = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.62, .66, .72, 1)
    s = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
    s.data.energy, s.rotation_euler = 2.6, (.75, .25, -.5)
    sc.collection.objects.link(s)
    me = bpy.data.meshes.new("sol")
    me.from_pydata([(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new("sol", me)
    m = bpy.data.materials.new("sol")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (.42, .41, .4, 1)
    me.materials.append(m)
    sc.collection.objects.link(o)
    cam = sc.camera = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    cam.data.clip_start = .01
    sc.collection.objects.link(cam)
    return cam


def matieres():
    """Matériaux des objets tenus : couleur de sommet, comme M_Accessoire dans Unreal."""
    for nom, metal, rug in (("clothc", 0, .85), ("acc_laiton", 1, .25), ("acc_mat", 0, .6), ("acc_cuir", 0, .5)):
        m = bpy.data.materials.get(nom) or bpy.data.materials.new(nom)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metal, rug
        v = m.node_tree.nodes.new("ShaderNodeVertexColor")
        v.layer_name = "Col"
        m.node_tree.links.new(v.outputs[0], b.inputs[0])


def vise(cam, but, az, h, d, foc):
    a = math.radians(az)
    cam.location = Vector(but) + Vector((d * math.cos(a), d * math.sin(a), h))
    cam.data.lens = foc
    cam.rotation_euler = (Vector(but) - cam.location).to_track_quat("-Z", "Y").to_euler()


def rend(cam, fichier, l, h):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = l, h
    sc.render.filepath = str(fichier)
    bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(str(fichier))
    p = np.array(i.pixels[:]).reshape(h, l, 4)
    bpy.data.images.remove(i)
    Path(fichier).unlink()
    return p


def ecrit_png(p, fichier):
    i = bpy.data.images.new("planche", p.shape[1], p.shape[0])
    i.pixels = p.ravel()
    i.filepath_raw, i.file_format = str(fichier), "PNG"
    i.save()
    bpy.data.images.remove(i)


# ------------------------------------------------------------------ FBX (mêmes réglages que tools/export_passants.py, qui se lance à l'import et ne peut donc pas être appelé)
def exporte_clip(rig, an, nom, fichier):
    act = bpy.data.actions.new(nom)
    rig.animation_data_create()
    rig.animation_data.action = act
    sq, n = an.sq, an.n + 1
    q = quat(np.einsum("bji,fbjk->fbik", sq.Lr, an.L))              # rotation de base : repos local -> local du clip
    for f in range(1, n):
        q[f] = np.where((q[f] * q[f - 1]).sum(-1, keepdims=True) < 0, -q[f], q[f])
    q[-1] = np.where((q[-1] * q[0]).sum(-1, keepdims=True) < 0, -q[0], q[0]) if np.abs(np.abs((q[-1] * q[0]).sum(-1)) - 1).max() < 1e-5 else q[-1]
    pel = sq.i["Pelvis"]
    loc = np.einsum("ji,fj->fi", sq.Rr[pel], an.B - sq.Hr[pel])
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    for f in range(n):
        for k, o in enumerate(sq.noms):
            pb = rig.pose.bones[o]
            pb.rotation_quaternion = q[f, k]
            pb.keyframe_insert("rotation_quaternion", frame=f + 1, group=o)
        rig.pose.bones["Bip01 Pelvis"].location = loc[f]
        rig.pose.bones["Bip01 Pelvis"].keyframe_insert("location", frame=f + 1, group="Bip01 Pelvis")
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end, sc.name = 1, n, nom
    fichier.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    kw = dict(filepath=str(fichier), use_selection=True, object_types={"ARMATURE"}, apply_scale_options="FBX_SCALE_ALL", add_leaf_bones=False, use_armature_deform_only=False, bake_anim=True,
              bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_step=1.,
              bake_anim_simplify_factor=0., path_mode="RELATIVE", colors_type="LINEAR", primary_bone_axis="Y", secondary_bone_axis="X", mesh_smooth_type="FACE")
    ok = bpy.ops.export_scene.fbx.get_rna_type().properties.keys()
    bpy.ops.export_scene.fbx(**{k: v for k, v in kw.items() if k in ok})
    rig.animation_data.action = None
    bpy.data.actions.remove(act)


def rig_export(g):
    import passants as P
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _, obs, arm, _ = P.import_char(REFERENCE[g])
    rig = P.clean_rig(arm, f"Armature_{g}")
    P.drop(obs)
    return rig


# ------------------------------------------------------------------ vers Unreal
S_UE = np.diag((1., -1., 1.))


def relatif_ue(R_os, p_os, R_ob, p_ob):
    """Place de l'objet dans l'os, repère d'Unreal : (décalage en cm, (roulis, tangage, lacet) en degrés)."""
    Ro, Rb = S_UE @ R_os @ S_UE, S_UE @ R_ob @ S_UE
    d = Ro.T @ (S_UE @ (np.asarray(p_ob) - np.asarray(p_os))) * 100
    p, y, r = decompose(Ro.T @ Rb)
    return [round(float(x), 2) for x in d], [round(float(x), 2) for x in (r, p, y)]
