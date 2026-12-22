"""Instruments des musiciens de rue, modelés autour du corps qui les joue (voir docs/UNREAL.md, « Musiciens »).

Repère de tous les objets : origine entre les pieds du musicien, qui regarde vers -y ; +x est sa gauche, z vers le haut, mètres. Les lèvres des hommes sont en LEVRES.
Unreal les attache à un os (`unreal/VieuxCarre/Data/musiciens.json`, écrit par `tools/pose_musiciens.py`) : le décalage par rapport à l'os est calculé, jamais réglé à la main.
Un objet qui bouge avec la main (coulisse du trombone, baguettes, micro, mailloche) est un maillage à part, modelé à sa place dans la première pose de la main.
Matériaux : acc_laiton (métal ; la couleur du sommet donne laiton, argent ou nickel), acc_mat (bois, peaux, vernis), acc_cuir. Instruments sans marque.
"""
import json
import math
from pathlib import Path

import numpy as np

from meshbuf import Frame, MeshBuf

TAU = 2 * math.pi
F0 = Frame((0, 0, 0), (1, 0))
L, M, C = "acc_laiton", "acc_mat", "acc_cuir"
LAITON, CLAIR, ARGENT, NACRE = "#c9a54e", "#d1ad58", "#d9d9d4", "#efe7d6"
LEVRES = np.array((-.006, -.134, 1.611))
SANGLES = Path(__file__).with_name("sangles.json")            # tracés plaqués sur les corps par pose_musiciens.py

# Distribution : pose -> corps (personnage:variante) qui la jouent, sans sac à dos ni chapeau de paille, un visage chacun. Le premier sert aux images de contrôle.
CORPS = {
    "joue_trompette": ["Male_Adult_17:1", "Male_Adult_07:0"], "joue_trombone": ["Male_Adult_13:0"], "joue_saxophone": ["Male_Adult_10:0", "Male_Adult_03:0", "Male_Adult_06:1"],
    "joue_souba": ["Male_Adult_11:1"], "joue_tambour": ["Male_Adult_20:1"], "joue_grosse_caisse": ["Male_Adult_08:1"], "joue_guitare": ["Male_Adult_09:0", "Male_Adult_16:0"],
    "chante": ["Male_Adult_12:1"], "chante_f": ["Female_Adult_17:1"],
}
A_SANGLE = {"saxophone": "joue_saxophone", "tambour": "joue_tambour", "grosse_caisse": "joue_grosse_caisse", "guitare": "joue_guitare"}      # une version par corps : la sangle suit ses épaules


def variante(nom, corps):
    """Nom de l'objet pour ce corps : `saxophone`, `saxophone_2`... pour les instruments à sangle, `nom` pour les autres."""
    i = CORPS[A_SANGLE[nom]].index(corps) if nom in A_SANGLE and corps in CORPS[A_SANGLE[nom]] else 0
    return nom if i == 0 else f"{nom}_{i + 1}"


# ------------------------------------------------------------------ outils
def _lisse(ctrl, n):
    """Courbe de Catmull-Rom par les points `ctrl`, rééchantillonnée en `n` points à pas constant."""
    ctrl = [np.array(c, float) for c in ctrl]
    c = [2 * ctrl[0] - ctrl[1]] + ctrl + [2 * ctrl[-1] - ctrl[-2]]
    pts = [.5 * (2 * b + (d - a) * t + (2 * a - 5 * b + 4 * d - e) * t * t + (3 * b - a - 3 * d + e) * t ** 3)
           for a, b, d, e in zip(c, c[1:], c[2:], c[3:]) for t in (k / 40 for k in range(40))] + [ctrl[-1]]
    return _repartit(pts, n)


def _repartit(pts, n):
    pts = np.array(pts)
    s = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))))
    u = np.linspace(0, s[-1], n)
    return np.stack([np.interp(u, s, pts[:, k]) for k in range(3)], axis=1)


def _unit(v):
    v = np.array(v, float)
    return v / np.linalg.norm(v)


def _anneaux(b, A, mat, col):
    n = len(A[0])
    for a, e in zip(A, A[1:]):
        for j in range(n):
            m = (j + 1) % n
            b.face([a[j], a[m], e[m], e[j]], mat, col, smooth=True)


def _tuyau(b, pts, rs, mat, col, n, t0=None, t1=None):
    """Tuyau continu de rayon variable le long de `pts` ; le repère est transporté d'un anneau au suivant (pas de torsion). `t0`, `t1` : directions aux bouts."""
    T = np.gradient(np.array(pts, float), axis=0)
    if t0 is not None:
        T[0] = t0
    if t1 is not None:
        T[-1] = t1
    T /= np.linalg.norm(T, axis=1)[:, None]
    a = np.cross(T[0], (0, 0, 1.) if abs(T[0][2]) < .9 else (1., 0, 0))
    A = []
    for p, t, r in zip(pts, T, rs):
        a = a - t * np.dot(a, t)
        a /= np.linalg.norm(a)
        c = np.cross(t, a)
        A.append([tuple(p + r * (math.cos(q) * a + math.sin(q) * c)) for q in (TAU * j / n for j in range(n))])
    _anneaux(b, A, mat, col)


def _tourne(b, profil, x, z, mat, col, n):
    """Surface de révolution d'axe y passant par (x, z) ; `profil` = [(rayon, y)], normales à gauche du sens de parcours."""
    for (r0, y0), (r1, y1) in zip(profil, profil[1:]):
        for j in range(n):
            a, e = TAU * j / n, TAU * (j + 1) / n
            p = lambda r, y, q: (x + r * math.cos(q), y, z + r * math.sin(q))
            f = [p(r0, y0, a), p(r0, y0, e), p(r1, y1, e), p(r1, y1, a)]
            b.face(f[1:] if r0 < 1e-5 else f[:3] if r1 < 1e-5 else f, mat, col, smooth=True)


class Axe:
    """Repère local d'un instrument : `d` le long du tube, `t` vers le haut, `x` vers la gauche du musicien."""

    def __init__(self, o, d, haut=(0, 0, 1)):
        self.o, self.d = np.array(o, float), _unit(d)
        self.t = _unit(np.array(haut, float) - self.d * np.dot(haut, self.d))
        self.x = np.cross(self.d, self.t)
        if self.x[0] < 0:
            self.x = -self.x

    def p(self, s, x=0., t=0.):
        return self.o + self.d * s + self.x * x + self.t * t


def _revol(b, o, d, profil, mat, col, n=16):
    """Surface de révolution d'axe `d` passant par `o` ; `profil` = [(s, rayon)] parcouru dans le sens de `d`, normales vers l'extérieur."""
    o, d = np.array(o, float), _unit(d)
    a = _unit(np.cross(d, (0, 0, 1.) if abs(d[2]) < .9 else (1., 0, 0)))
    c = np.cross(d, a)
    A = [[tuple(o + d * s + max(r, 0) * (math.cos(q) * a + math.sin(q) * c)) for q in (TAU * j / n for j in range(n))] for s, r in profil]
    for (_, r0), (_, r1), P, Q in zip(profil, profil[1:], A, A[1:]):
        for j in range(n):
            m = (j + 1) % n
            f = [P[j], P[m], Q[m], Q[j]]
            b.face(f[1:] if r0 < 1e-6 else f[:3] if r1 < 1e-6 else f, mat, col, smooth=True)


def _arc(c, u, v, r, a0, a1, n=9):
    """Points d'un arc de centre c : c + r (cos u + sin v), angles en degrés."""
    return [np.array(c) + r * (math.cos(q) * _unit(u) + math.sin(q) * _unit(v)) for q in np.radians(np.linspace(a0, a1, n))]


def _pavillon(b, o, d, r0, R, long, n=40, ouvert=.0015):
    """Pavillon évasé (loi de Bessel) du rayon `r0` au bord `R`, paroi intérieure, bord roulé. `o` : début, `d` : sens du souffle."""
    u0 = long / ((R / r0) ** (1 / .7) - 1)
    r = lambda u: R * (u0 / (u + u0)) ** .7                    # u : distance au bord
    us = [long * k for k in (1, .85, .7, .56, .44, .34, .26, .19, .14, .1, .07, .045, .025, .012, 0)]
    _revol(b, o, d, [(long - u, r(u)) for u in us], L, LAITON, n)
    _revol(b, o, d, [(long - u, r(u) - ouvert) for u in us[::-1]], L, CLAIR, n)
    q = .0022
    _revol(b, o, d, [(long + q * math.sin(a), R + q * math.cos(a)) for a in np.linspace(-math.pi, math.pi, 9)], L, LAITON, n)


def _embouchure(b, o, d, k=1.):
    """Embouchure argentée posée sur les lèvres : `o` au bord du bassin, `d` : sens du souffle. k = 1 : trompette ; 1,5 : trombone."""
    p = [(.012, 0), (.012, .0055), (.0, .0085), (-.0012, .0115), (0, .0135), (.004, .0137), (.012, .0118), (.02, .0085), (.03, .0062), (.05, .005), (.082, .0045)]
    _revol(b, o, d, [(s * k, r * k) for s, r in p], L, ARGENT, 18)


def _piston(b, o, h, bas, haut, r, bouton, enfonce=0.):
    """Piston : `o` au centre du corps, `h` vers le haut ; corps de -bas à +haut, bouton nacré `bouton` au-dessus."""
    _revol(b, o, h, [(-bas - .008, 0), (-bas - .008, r * .5), (-bas - .004, r * .95), (-bas, r * 1.12), (-bas + .008, r * 1.12), (-bas + .009, r), (haut - .009, r), (haut - .008, r * 1.12),
                     (haut, r * 1.12), (haut + .003, r * .8), (haut + .003, .0022), (haut + bouton, .0022)], L, LAITON, 16)
    _revol(b, o, h, [(haut + bouton, .0022), (haut + bouton, .0075), (haut + bouton + .003, .0075)], L, ARGENT, 14)
    _revol(b, o, h, [(haut + bouton + .003, .0066), (haut + bouton + .0036, .0055), (haut + bouton + .0036, 0)], M, NACRE, 14)


def _ruban(b, pts, normales, larg, ep, mat, col):
    """Sangle plate : `pts` le long de la sangle, `normales` vers l'extérieur du corps."""
    pts, N = np.array(pts, float), np.array(normales, float)
    T = np.gradient(pts, axis=0)
    A = []
    for p, t, n in zip(pts, T, N):
        t = _unit(t)
        n = _unit(n - t * np.dot(n, t))
        c = np.cross(t, n)
        A.append([tuple(p + c * sx * larg / 2 + n * sn * ep) for sx, sn in ((-1, 0), (1, 0), (1, 1), (-1, 1))])
    for a, e in zip(A, A[1:]):
        for j in range(4):
            m = (j + 1) % 4
            b.face([a[j], a[m], e[m], e[j]], mat, col)


def _sangle(b, nom, corps, larg=.035, col="#1d1a18", mat=C):
    """Sangle plaquée sur le corps (tools/sangles.json) ; rien si elle n'a pas encore été calculée."""
    s = json.loads(SANGLES.read_text(encoding="utf-8")).get(f"{nom}|{corps}") if SANGLES.exists() else None
    if s:
        _ruban(b, s["points"], s["normales"], larg, .003, mat, col)


# ------------------------------------------------------------------ cuivres
A_TROMPETTE = Axe(LEVRES, (0, -1, -.1))


def trompette():
    """Trompette en si bémol : branche d'embouchure à droite, pavillon à gauche, trois pistons, coulisses d'accord et des premier et troisième pistons."""
    b, A = MeshBuf(), A_TROMPETTE
    p = A.p
    _embouchure(b, A.o, A.d, 1.)
    _revol(b, p(.074), A.d, [(0, .0046), (0, .0068), (.03, .0068), (.031, .0058)], L, LAITON, 12)
    r, bas = .0058, -.062
    # branche d'embouchure -> grande coulisse d'accord (devant) -> troisième piston
    br = [p(.09, -.004), p(.18, -.013), p(.33, -.013)] + _arc(p(.36, -.013, bas / 2), A.t, A.d, -bas / 2, 0, 180) + [p(.33, -.013, bas), p(.272, -.013, bas)]
    _tuyau(b, br, [r] * len(br), L, LAITON, 12)
    for t in (0, bas):
        _revol(b, p(.29, -.013, t), A.d, [(0, r), (0, .0072), (.042, .0072), (.042, r)], L, LAITON, 12)
    b.tube([tuple(p(.352, -.013, 0)), tuple(p(.352, -.013, bas))], .0025, L, LAITON, n=8, smooth=True)
    # pistons
    for k, s in enumerate((.198, .2235, .249)):
        _piston(b, p(s, 0, -.034), A.t, .058, .05, .0098, (.026, .014, .026)[k])
    for s, x, t in ((.2108, 0, -.012), (.2362, 0, -.012), (.2108, 0, -.058), (.2362, 0, -.058)):
        _revol(b, p(s - .004, x, t), A.d, [(0, .0062), (.008, .0062)], L, LAITON, 10)
    # du premier piston au pavillon : retour en arrière, coude, départ vers l'avant
    pav = [p(.19, .008, bas), p(.12, .013, bas)] + _arc(p(.105, .013, bas / 2), -A.t, -A.d, -bas / 2, 0, 180) + [p(.13, .013, 0), p(.2, .013, 0), p(.27, .013, 0)]
    _tuyau(b, pav, list(np.linspace(.006, .0085, len(pav))), L, LAITON, 14)
    _pavillon(b, p(.27, .013, 0), A.d, .0085, .0615, .215, 40)
    for s in (.155, .3):                                       # entretoises entre branche et pavillon
        b.tube([tuple(p(s, -.013, 0)), tuple(p(s, .013, 0))], .0025, L, LAITON, n=8, smooth=True)
    # coulisse du premier piston (vers le joueur, à gauche) et du troisième (vers l'avant, avec anneau)
    for s0, s1, x, t0, t1 in ((.19, .135, .026, -.03, -.05), (.262, .345, .02, -.028, -.05)):
        sg = 1 if s1 > s0 else -1
        c = _arc(p(s1, x, (t0 + t1) / 2), A.t, A.d * sg, (t0 - t1) / 2, 0, 180, 7)
        pts = [p(s0 - .002 * sg, .006, t0), p(s0 + .012 * sg, x, t0)] + c + [p(s0 + .012 * sg, x, t1), p(s0 - .002 * sg, .006, t1)]
        _tuyau(b, pts, [.0052] * len(pts), L, LAITON, 10)
    a = _arc(p(.315, .02, -.016), A.d, A.t, .011, 0, 360, 15)
    _tuyau(b, a, [.0017] * 15, L, LAITON, 6)
    a = _arc(p(.272, -.022, .006), A.d, A.t, .011, -60, 200, 11)   # crochet du petit doigt
    _tuyau(b, a, [.0017] * 11, L, LAITON, 6)
    return b


A_TROMBONE = Axe(LEVRES, (0, -1, -.16))
B_X, B_T = .055, -.062                                          # second tube de la coulisse, par rapport au premier


def trombone():
    """Trombone ténor, partie fixe : embouchure, coulisse intérieure, col et pavillon sur l'épaule gauche. La coulisse extérieure est `trombone_coulisse`."""
    b, A = MeshBuf(), A_TROMBONE
    p = A.p
    _embouchure(b, A.o, A.d, 1.5)
    _revol(b, p(.105), A.d, [(0, .007), (0, .0098), (.05, .0098), (.05, .0078), (.09, .0078), (.09, .0068)], L, LAITON, 14)
    for x, t in ((0, 0), (B_X, B_T)):
        _revol(b, p(.15, x, t), A.d, [(0, .0068), (.56, .0068)], L, ARGENT, 12)
    _revol(b, p(.105, B_X, B_T), A.d, [(0, .008), (0, .0105), (.055, .0105), (.055, .0068)], L, LAITON, 14)
    b.tube([tuple(p(.145)), tuple(p(.145, B_X, B_T))], .0045, L, LAITON, n=10, smooth=True)
    # col : du second tube vers l'arrière par-dessus l'épaule, coulisse d'accord derrière la tête, retour vers l'avant
    gx, gt, hx, ht = .112, -.048, .138, .07
    col = _lisse([p(.12, B_X, B_T), p(.07, B_X + .008, B_T), p(.0, .095, -.055), p(-.08, gx, gt), p(-.25, gx, gt)], 22)
    m = (np.array(p(0, gx, gt)) + p(0, hx, ht)) / 2
    u = _unit(np.array(p(0, gx, gt)) - p(0, hx, ht))
    R = np.linalg.norm(np.array(p(0, gx, gt)) - p(0, hx, ht)) / 2
    coude = _arc(m - A.d * .29, u, -A.d, R, 0, 180, 13)
    fin = [p(s, hx, ht) for s in (-.24, -.16, -.08, .0)]
    t = np.vstack([col, coude, fin])
    _tuyau(b, t, list(np.linspace(.007, .0125, len(t))), L, LAITON, 16, None, A.d)
    for q in (gx, gt), (hx, ht):
        _revol(b, p(-.275, *q), A.d, [(0, .0102), (0, .0138), (.03, .0138), (.03, .0102)], L, LAITON, 16)
    _pavillon(b, p(0, hx, ht), A.d, .0125, .102, .4, 44)
    for s in (-.2, .03):                                       # entretoises
        q = p(s, gx, gt) if s < 0 else p(s, .083, -.058)
        b.tube([tuple(q), tuple(p(s, hx, ht))], .0035, L, LAITON, n=8, smooth=True)
    return b


def trombone_coulisse():
    """Coulisse extérieure en première position : deux tubes, coude, barre de tenue. Suit la main droite."""
    b, A = MeshBuf(), A_TROMBONE
    p = A.p
    for x, t in ((0, 0), (B_X, B_T)):
        _revol(b, p(.19, x, t), A.d, [(0, .0068), (0, .0092), (.03, .0092), (.03, .0082), (.52, .0082)], L, LAITON, 14)
    m = (p(.71) + p(.71, B_X, B_T)) / 2
    u = _unit(p(.71) - p(.71, B_X, B_T))
    R = np.linalg.norm(p(.71) - p(.71, B_X, B_T)) / 2
    c = [p(.7)] + _arc(m + A.d * .01, u, A.d, R, 0, 180, 13) + [p(.7, B_X, B_T)]
    _tuyau(b, c, [.0088] * len(c), L, LAITON, 14)
    b.tube([tuple(p(.205)), tuple(p(.205, B_X, B_T))], .0052, L, LAITON, n=10, smooth=True)
    _revol(b, m + A.d * (.01 + R), A.d, [(0, .006), (.012, .006), (.014, .004), (.014, 0)], C, "#201c1a", 10)
    return b


# points de passage du col de cygne (mm), de l'embouchure aux pistons
EMBOUCHURE = [(-6, -256, 1611), (-9, -288, 1605), (-30, -322, 1555), (-70, -342, 1455), (-95, -332, 1365), (-100, -305, 1295), (-100, -292, 1262)]


def soubassophone():
    """Soubassophone des fanfares, d'après le modèle 3D Builds du 22/12/2026 (mêmes courbes, ajustées au corps des passants : voir docs/UNREAL.md).
    Porté, pas tenu : l'origine est entre les pieds du musicien, qui regarde vers -y ; la boucle passe sur l'épaule gauche (+x) et sous la hanche droite."""
    b = MeshBuf()
    L, c, argent, nacre = "acc_laiton", "#c9a54e", "#d9d9d4", "#efe7d6"
    V = lambda *q: np.array(q, float) / 1000
    # boucle : un tour et quart autour du corps, de 48 à 92 mm de diamètre
    th = math.radians(51)
    U, N = np.array((math.cos(th), 0, math.sin(th))), np.array((-math.sin(th), 0, math.cos(th)))
    def helice(t):
        ph = math.radians(-90 + 450 * t)
        return V(0, 0, 1230) + U * .32 * math.cos(ph) + np.array((0, .222 * math.sin(ph), 0)) - N * .162 * (1 - t)
    boucle = _repartit([helice(k / 600) for k in range(601)], 64)
    r_b = lambda u: .024 + .022 * u ** 1.2
    t0, t1 = boucle[1] - boucle[0], boucle[-1] - boucle[-2]
    t0, t1 = t0 / np.linalg.norm(t0), t1 / np.linalg.norm(t1)
    _tuyau(b, boucle, [r_b(k / 63) for k in range(64)], L, c, 20, t0, t1)
    # col : de l'épaule gauche au pavillon
    col = _lisse([boucle[-1], boucle[-1] + .09 * t1, V(185, 180, 1628), V(158, 280, 1800), V(120, 335, 1975), V(80, 322, 2097), V(50, 282, 2132), V(40, 236, 2130)], 34)
    _tuyau(b, col, [.046 + .013 * k / 33 for k in range(34)], L, c, 20, t1, (0, -1, 0))
    # première branche : des pistons à la boucle par la coulisse d'accord
    branche = _lisse([V(-186, -300, 1185), V(-232, -305, 1150), V(-240, -300, 1060), V(-205, -292, 985), V(-115, -272, 968), V(-15, -256, 1012), boucle[0] - .07 * t0, boucle[0]], 30)
    _tuyau(b, branche, [.015 + .009 * k / 29 for k in range(30)], L, c, 14, (-1, 0, 0), t0)
    # bagues des raccords
    for pts, i, r in ((branche, 16, .0235), (col, 8, .0535), (boucle, 21, .034), (boucle, 42, .0415)):
        t = pts[i + 1] - pts[i - 1]
        t /= np.linalg.norm(t)
        q = [pts[i] + t * s for s in (-.013, -.012, .012, .013)]
        _tuyau(b, q, [r - .006, r, r, r - .006], L, c, 20)
    # haubans
    for q, p in ((V(-150, -290, 1160), boucle), (V(-110, -290, 1240), boucle), (col[14], boucle[38:56])):
        b.tube([tuple(q), tuple(min(p, key=lambda z: np.linalg.norm(z - q)))], .0045, L, c, n=8, smooth=True)
    # pavillon : paroi de 2 mm, bord roulé, bande de renfort ; collier de serrage
    R, l = .33, .52
    u0 = l / ((R / .059) ** (1 / .75) - 1)
    r = lambda u: R * (u0 / (u + u0)) ** .75
    us = [0, .004, .008, .014, .02, .03, .04, .055, .07, .09, .11, .16, .23, .31, .4, .47, .52]
    x, z, y0 = .04, 2.13, -.32
    _tourne(b, [(.059, y0 + l + .035)] + [(r(u), y0 + u) for u in reversed(us)], x, z, L, c, 48)
    _tourne(b, [(r(u) - .002, y0 + u) for u in us] + [(.057, y0 + l + .035)], x, z, L, "#d1ad58", 48)
    _tourne(b, [(R - .0005 + .0055 * math.cos(q), y0 + .002 - .0055 * math.sin(q)) for q in (TAU * k / 10 for k in range(11))], x, z, L, c, 48)
    _tourne(b, [(r(.2) - .001, y0 + .2), (r(.2) + .0018, y0 + .199), (r(.175) + .0018, y0 + .175), (r(.15) + .0018, y0 + .151), (r(.15) - .001, y0 + .15)], x, z, L, c, 48)
    _tourne(b, [(.058, .27), (.066, .27), (.067, .268), (.067, .239), (.066, .237), (.058, .237)], x, z, L, c, 32)
    F = Frame((x, .254, 0))
    b.frustum(F, 0, 0, .007, .007, 2.19, 2.209, 10, L, c, smooth=True)
    b.frustum(F, 0, 0, .015, .015, 2.207, 2.217, 14, L, c, smooth=True)
    # trois pistons, boutons nacrés, coulisses
    for x, ln, z in ((-.18, .125, 1.285), (-.14, .06, 1.23), (-.1, .095, 1.255)):
        F, y = Frame((x, -.3, 0)), -.3
        for r0, r1, a, e, n, k in ((.012, .0185, 1.124, 1.13, 18, c), (.0185, .0185, 1.13, 1.15, 18, c), (.017, .017, 1.15, 1.3, 18, c), (.019, .019, 1.3, 1.312, 18, c),
                                   (.0045, .0045, 1.312, 1.346, 8, argent), (.012, .012, 1.346, 1.353, 14, c)):
            b.frustum(F, 0, 0, r0, r1, a, e, n, L, k, smooth=True)
        b.frustum(F, 0, 0, .0085, .0085, 1.353, 1.354, 14, "acc_mat", nacre, smooth=True)
        coude = lambda zc, s: [(x, y - .062 - .016 * math.sin(q), zc + s * .016 * (1 - math.cos(q))) for q in (math.pi / 2 * k / 5 for k in range(6))]
        pts = [(x, y - .012, z)] + coude(z, -1) + coude(z - ln, 1)[::-1] + [(x, y - .012, z - ln)]
        _tuyau(b, np.array(pts), [.011] * len(pts), L, c, 12, (0, -1, 0), (0, 1, 0))
    b.tube([(-.18, -.288, 1.2), (-.1, -.288, 1.2)], .01, L, c, n=10, smooth=True)
    # branche d'embouchure (col de cygne) et embouchure argentée
    g = _lisse([V(*q) for q in EMBOUCHURE], 26)
    _tuyau(b, g, [.008 + .004 * k / 25 for k in range(26)], L, c, 12, (0, -1, 0))
    ex, ey, ez = g[0]
    _tourne(b, [(.007, ey - .002), (.011, ey - .002), (.011, ey + .026), (.007, ey + .026)], ex, ez, L, c, 14)
    p = [(.0055, -.004), (.0068, 0), (.0075, .064), (.009, .09), (.016, .102), (.0185, .115), (.0175, .118), (.013, .118), (.0125, .11), (.0022, .096), (0, .096)]
    _tourne(b, [(r_, ey + y) for r_, y in p[::-1]][::-1], ex, ez, L, argent, 18)
    return b


# ------------------------------------------------------------------ saxophone ténor
def _axe_saxo():
    """Ligne du corps : du haut (sous le bocal) au bas, devant le côté droit du ventre."""
    return np.array((-.03, -.3, 1.53)), np.array((-.135, -.255, .975))


def saxophone(corps=None):
    """Saxophone ténor : bec noir, bocal, corps conique, culasse, pavillon vers l'avant, plateaux, tringles, garde ; cordon autour du cou."""
    b = MeshBuf()
    h, f = _axe_saxo()
    d = _unit(f - h)
    av = _unit(np.array((-.15, -1, 0)) - d * np.dot((-.15, -1, 0), d))   # vers l'avant, perpendiculaire au corps
    g = _unit(np.cross(d, av))
    if g[0] < 0:
        g = -g
    e = _unit((0, -1, -.28))
    o = LEVRES + (0, .012, .0)
    _revol(b, o, e, [(0, 0), (.0, .0045), (.01, .007), (.03, .0105), (.075, .0125), (.085, .0125), (.087, .009)], C, "#141416", 16)       # bec
    _revol(b, o, e, [(.04, .0125), (.042, .0137), (.062, .0142), (.064, .013)], L, LAITON, 16)                                           # ligature
    boc = _lisse([o + e * .085, o + e * .115 + (0, 0, .004), o + (-.008, -.165, -.036), h + d * -.012, h + d * .015], 16)
    _tuyau(b, boc, list(np.linspace(.0085, .0125, 16)), L, LAITON, 16, e, d)
    _revol(b, h, d, [(-.006, .0125), (-.006, .0172), (.02, .0172), (.02, .0135)], L, LAITON, 18)
    long = np.linalg.norm(f - h)
    rc = lambda s: .0135 + .0215 * s / long
    _revol(b, h, d, [(s, rc(s)) for s in np.linspace(.01, long, 14)], L, LAITON, 22)
    # culasse puis pavillon qui remonte devant
    Rq = .052
    cul = _arc(f + av * Rq, -av, d, Rq, 0, 180, 13)
    _tuyau(b, cul, list(np.linspace(.035, .042, 13)), L, LAITON, 22, d, -d)
    haut = f + av * 2 * Rq
    dp = _unit(-d + av * .16)
    _tuyau(b, [haut, haut - d * .06, haut - d * .12 + av * .004], [.042, .0445, .0475], L, LAITON, 22, -d, dp)
    _pavillon(b, haut - d * .12 + av * .004, dp, .0475, .078, .13, 36, .002)
    for q in (f, haut):
        _revol(b, q - d * .012, d, [(0, .034), (0, .041), (.02, .0425), (.02, .034)] if q is f else [(0, .042), (0, .047), (.02, .047), (.02, .042)], L, LAITON, 22)
    # plateaux le long du corps (devant et à gauche), tringles, clés de paume
    for k, s in enumerate(np.linspace(.09, long - .03, 11)):
        r = .0095 + .0085 * s / long
        n = _unit(av * .92 + g * (.4 if k % 2 else .25))
        c = h + d * s + n * (rc(s) - .001)
        _revol(b, c, n, [(0, r * .8), (.005, r * .8), (.0055, r), (.009, r), (.0095, r * .85), (.0075, r * .5), (.0075, 0)], L, CLAIR, 16)
        if 1 <= k <= 3 or 6 <= k <= 8:
            _revol(b, c + n * .009, n, [(-.001, .0085), (.002, .0085), (.0026, .007), (.0022, 0)], M, NACRE, 12)
        q = h + d * s + n * (rc(s) + .0065)
        b.tube([tuple(q), tuple(h + d * s + _unit(g + av * .15) * (rc(s) + .008))], .0024, L, LAITON, n=6, smooth=True)
    for w, s0, s1, r in ((_unit(g + av * .15), .06, long * .52, .0028), (_unit(g + av * .15), long * .55, long - .01, .0028), (_unit(-g + av * .3), .1, long - .02, .0024), (_unit(-g - av * .1), .2, long, .0024)):
        b.tube([tuple(h + d * s + w * (rc(s) + .008)) for s in (s0, s1)], r, L, ARGENT, n=8, smooth=True)
        for s in np.linspace(s0, s1, 5):
            b.tube([tuple(h + d * s + w * (rc(s) - .002)), tuple(h + d * s + w * (rc(s) + .009))], .0022, L, LAITON, n=6, smooth=True)
    for s, w in ((.07, -g), (.1, _unit(-g - av)), (.13, _unit(g - av * .3))):
        c = h + d * s + w * (rc(s) + .004)
        _revol(b, c, w, [(0, .008), (.004, .011), (.008, .011), (.009, .006), (.009, 0)], L, CLAIR, 14)
    # grands plateaux de la culasse et du pavillon, garde
    for q, r in ((haut - d * .02, .022), (haut - d * .1, .024)):
        c = q + _unit(g + av * .2) * .044
        n = _unit(g + av * .2)
        _revol(b, c, n, [(0, r * .85), (.005, r), (.009, r), (.0105, r * .8), (.0085, r * .4), (.0085, 0)], L, CLAIR, 20)
        a = _arc(c + n * .021, d, np.cross(n, d), r * .9, 0, 360, 17)
        _tuyau(b, a, [.0018] * 17, L, LAITON, 6)
        for q_ in (0, 120, 240):
            v = a[int(q_ / 22.5)]
            b.tube([tuple(v), tuple(v - n * .021)], .0018, L, LAITON, n=6, smooth=True)
    b.tube([tuple(h + d * (long * .6) + av * rc(long * .6)), tuple(haut - d * .16 - av * .045)], .003, L, LAITON, n=8, smooth=True)       # entretoise corps - pavillon
    # anneau et cordon
    a = _arc(h + d * .24 - av * (rc(.24) + .008), d, av, .008, 0, 360, 13)
    _tuyau(b, a, [.0018] * 13, L, LAITON, 6)
    _sangle(b, "saxophone", corps, .022)
    return b


# ------------------------------------------------------------------ percussions
CAISSE = Axe((-.005, -.36, 1.0), (0, -.1, 1), (0, -1, 0))         # d : axe du fût


def tambour(corps=None):
    """Caisse claire de défilé (36 cm) : fût verni, cercles chromés, tirants, timbre ; portée par une sangle double."""
    b, A = MeshBuf(), CAISSE
    o, d, H, R = A.o, A.d, .075, .175
    _revol(b, o, d, [(-H, R - .003), (H, R - .003)], M, "#7d1a1c", 40)
    for s in (-1, 1):
        _revol(b, o, d, [(s * H - .012, R - .004), (s * H - .012, R + .006), (s * H + .004, R + .006), (s * H + .008, R + .003), (s * H + .008, R - .006), (s * H, R - .006)], L, ARGENT, 40)
    _revol(b, o, d, [(H + .003, R - .004), (H + .0035, 0)], M, "#ebe6d9", 40)
    _revol(b, o, d, [(-H - .0035, 0), (-H - .003, R - .004)], M, "#ddd8ca", 40)
    for k in range(10):
        a = TAU * (k + .5) / 10
        n = A.x * math.cos(a) + A.t * math.sin(a)
        q = o + n * (R + .0095)
        b.tube([tuple(q - d * (H + .002)), tuple(q + d * (H + .002))], .003, L, ARGENT, n=8, smooth=True)
        _revol(b, o + n * (R + .003), n, [(-.006, .008), (.01, .007), (.012, .004), (.012, 0)], L, ARGENT, 10)
    for x in np.linspace(-.02, .02, 9):                         # timbre
        b.tube([tuple(o - d * (H + .006) + A.x * x + A.t * s * (R - .02)) for s in (-1, 1)], .0009, L, ARGENT, n=4)
    _sangle(b, "tambour_d", corps, .045, "#e8e4da")
    _sangle(b, "tambour_g", corps, .045, "#e8e4da")
    return b


def _baguette(tenue, bout, long=.4, tete=False):
    """Baguette passant par `tenue` (dans la main), l'olive en `bout`."""
    b = MeshBuf()
    d = _unit(np.array(bout) - np.array(tenue))
    o = np.array(bout) - d * long
    if tete:                                                   # mailloche de grosse caisse
        _revol(b, o, d, [(0, 0), (.001, .008), (.02, .0085), (.03, .0075), (long - .03, .0075)], M, "#b88b56", 12)
        _revol(b, o, d, [(long - .062, 0)] + [(long - .031 - .031 * math.cos(a), .031 * math.sin(a)) for a in np.linspace(.25, math.pi - .05, 9)] + [(long, 0)], M, "#e9e3d3", 18)
    else:
        _revol(b, o, d, [(0, 0), (.001, .0055), (.006, .0072), (long - .09, .0072), (long - .022, .0038), (long - .016, .0036), (long - .011, .0052), (long - .005, .0052), (long - .001, .003), (long, 0)],
               M, "#c79a62", 12)
    return b


# prise des baguettes (dans la main) et point frappé : première pose de la main, baguette posée sur la peau
BAG = {"R": ((-.215, -.262, 1.13), (-.03, -.415, 1.084)), "L": ((.205, -.262, 1.13), (.025, -.41, 1.084))}
MAILLOCHE = ((-.335, -.32, 1.18), (-.198, -.54, 1.12))
TIGE = ((.25, -.345, 1.505), (.085, -.44, 1.45))


def grosse_caisse(corps=None):
    """Grosse caisse de fanfare (56 cm), axe d'une main à l'autre, cymbale fixée dessus ; portée par un harnais."""
    b = MeshBuf()
    o, d, R, H = np.array((0, -.475, 1.1)), np.array((1., 0, 0)), .28, .16
    _revol(b, o, d, [(-H, R - .004), (H, R - .004)], M, "#f0ece0", 48)
    for s in (-1, 1):
        _revol(b, o, d, [(s * H - .018, R - .006), (s * H - .018, R + .01), (s * H + .014, R + .01), (s * H + .014, R - .012), (s * H, R - .012)], M, "#7d1a1c", 48)
        _revol(b, o, d, [(H + .004, R - .01), (H + .0045, 0)] if s > 0 else [(-H - .0045, 0), (-H - .004, R - .01)], M, "#e6e0cf", 48)
    for k in range(10):
        a = TAU * (k + .5) / 10
        n = np.array((0, math.cos(a), math.sin(a)))
        q = o + n * (R + .016)
        b.tube([tuple(q - d * (H + .012)), tuple(q + d * (H + .012))], .0035, L, ARGENT, n=8, smooth=True)
        for s in (-1, 1):
            b.tube([tuple(q + d * s * (H + .01)), tuple(q + d * s * (H + .01) - n * .03)], .005, L, ARGENT, n=8, smooth=True)
    # cymbale sur sa tige
    z = o[2] + R
    _revol(b, (0, -.475, z), (0, 0, 1), [(-.01, .02), (.004, .018), (.006, .006), (.075, .006), (.075, .011), (.09, .011), (.092, 0)], L, ARGENT, 14)
    _revol(b, (0, -.475, z), (0, 0, 1), [(.05, .2), (.0515, .2), (.06, .12), (.066, .05), (.074, .04), (.082, .02), (.083, .006)], L, "#c2a04a", 44)
    _revol(b, (0, -.475, z), (0, 0, 1), [(.08, .006), (.079, .02), (.071, .04), (.063, .05), (.057, .12), (.0485, .2), (.05, .2)], L, "#b8963f", 44)
    # patte du harnais, contre le ventre
    b.box(F0, -.09, .09, -.2, -.185, 1.02, 1.3, C, "#211d1b")
    _sangle(b, "caisse_d", corps, .05)
    _sangle(b, "caisse_g", corps, .05)
    return b


# ------------------------------------------------------------------ guitare
GUITARE_O = np.array((-.02, -.235, 1.135))                       # jonction caisse - manche, sur la table
GUITARE = Axe(GUITARE_O, (.93, -.03, .37), (0, -1, 0))           # d : vers la tête ; t : vers l'avant (normale de la table)


def guitare(corps=None):
    """Guitare folk : caisse en huit galbée, table en épicéa, rosace, chevalet, manche à frettes, tête à six mécaniques, cordes ; sangle à l'épaule gauche."""
    b, A = MeshBuf(), GUITARE
    p = lambda s, x, t: A.p(s, x, t)
    lon, ep = .49, .1
    # demi-largeur le long de la caisse (0 au manche, 1 au bas) : épaules .145, taille .12, hanches .2
    K = np.array([(0, .0), (.012, .062), (.05, .108), (.12, .138), (.2, .145), (.3, .134), (.41, .121), (.5, .13), (.62, .17), (.74, .196), (.84, .195), (.92, .16), (.975, .098), (.995, .04), (1, 0)])
    u = np.concatenate((np.linspace(0, .05, 7), np.linspace(.08, .92, 24), np.linspace(.94, 1, 8)))
    w = np.interp(u, K[:, 0], K[:, 1])
    w[1:-1] = (w[:-2] + 2 * w[1:-1] + w[2:]) / 4
    tour = [(-k * lon, v) for k, v in zip(u, w)] + [(-k * lon, -v) for k, v in list(zip(u, w))[-2:0:-1]]
    n = len(tour)
    def face(t, sens, col, retrait=0.):
        c = [p(s * (1 - retrait) - lon / 2 * retrait, x * (1 - retrait), t) for s, x in tour]
        for i in range(1, len(u) - 1):                          # bandes en travers : pas d'éventail sur une forme en huit
            a, e, f_, g_ = c[i], c[i + 1], c[(n - i - 1) % n], c[(n - i) % n]
            q = [a, e, f_, g_] if i + 1 < len(u) - 1 else [a, e, g_]
            b.face([tuple(v) for v in (q if sens else q[::-1])], M, col)
        b.face([tuple(v) for v in ((c[0], c[1], c[-1]) if sens else (c[-1], c[1], c[0]))], M, col)
    cote = [[tuple(p(s, x, t)) for s, x in tour] for t in (-ep, 0)]
    _anneaux(b, cote, M, "#6d3a1c")
    face(0, True, "#cf9a55")
    face(-ep, False, "#6a371b")
    for t in (.0004, -ep - .0004):                              # filet clair du bord
        F_ = [[tuple(p(s * (1 - r) - lon / 2 * r, x * (1 - r), t)) for s, x in tour] for r in ((0, .025) if t > 0 else (.025, 0))]
        _anneaux(b, F_, M, "#e9dfc6")
    ros = p(-.145, 0, 0)
    _revol(b, ros, A.t, [(.0006, .056), (.0008, .049)], M, "#2a1a12", 28)
    _revol(b, ros, A.t, [(.001, .049), (.001, 0)], M, "#120c09", 28)
    bx = lambda s0, s1, x0, x1, t0, t1, mat, col: [b.face([tuple(p(*q)) for q in f], mat, col) for f in (
        [(s0, x0, t1), (s1, x0, t1), (s1, x1, t1), (s0, x1, t1)][::-1], [(s0, x0, t0), (s1, x0, t0), (s1, x1, t0), (s0, x1, t0)],
        [(s0, x0, t0), (s0, x0, t1), (s1, x0, t1), (s1, x0, t0)][::-1], [(s0, x1, t0), (s0, x1, t1), (s1, x1, t1), (s1, x1, t0)],
        [(s0, x0, t0), (s0, x1, t0), (s0, x1, t1), (s0, x0, t1)][::-1], [(s1, x0, t0), (s1, x1, t0), (s1, x1, t1), (s1, x0, t1)])]
    bx(-.345, -.32, -.085, .085, 0, .008, M, "#2b1a12")          # chevalet
    bx(-.331, -.328, -.037, .037, .008, .0115, M, "#efe9d8")
    # manche (section en D), touche, frettes, sillet, tête
    nm = .36
    P = [[tuple(p(s, .0265 * (1 - .18 * max(s, 0) / nm) * math.cos(a), .001 - .021 * math.sin(a))) for a in np.linspace(0, math.pi, 9)] for s in (.0, .09, .18, .27, nm)]
    for a, e in zip(P, P[1:]):
        for j in range(8):
            b.face([a[j], a[j + 1], e[j + 1], e[j]], M, "#8a5a30", smooth=True)
    bx(-.085, nm, -.0255, .0255, .0005, .0065, M, "#2b1b13")
    for k in range(1, 20):
        s = nm - .655 * (1 - 2 ** (-k / 12))
        if s > -.083:
            b.tube([tuple(p(s, -.025, .0068)), tuple(p(s, .025, .0068))], .0009, L, ARGENT, n=6)
        if k in (3, 5, 7, 9, 12, 15) and s > -.07:
            _revol(b, p(s + .013, 0, .0066), A.t, [(0, .003), (.0002, 0)], M, NACRE, 10)
    bx(nm, nm + .005, -.0225, .0225, .0, .0095, M, "#efe9d8")
    c = [(nm, .023, 0), (nm + .03, .035, -.006), (nm + .19, .03, -.034), (nm + .19, -.03, -.034), (nm + .03, -.035, -.006), (nm, -.023, 0)]
    T_ = [[tuple(p(s, x, t - e)) for s, x, t in c] for e in (.015, 0)]
    b.face(T_[1], M, "#3a2415")
    b.face(T_[0][::-1], M, "#3a2415")
    for j in range(6):
        b.face([T_[0][j], T_[0][(j + 1) % 6], T_[1][(j + 1) % 6], T_[1][j]], M, "#3a2415")
    for k in range(6):
        sg, s = (1 if k < 3 else -1), nm + .05 + .05 * (k % 3)
        t = -.006 - .028 * (s - nm - .03) / .16
        _revol(b, p(s, sg * .017, t), A.t, [(0, .005), (.012, .0035), (.013, 0)], L, ARGENT, 10)
        b.tube([tuple(p(s, sg * .03, t - .008)), tuple(p(s, sg * .045, t - .008))], .0025, L, ARGENT, n=8, smooth=True)
        _revol(b, p(s, sg * .043, t - .008), A.x * sg, [(0, .004), (.004, .0085), (.012, .0085), (.015, .004), (.015, 0)], M, NACRE, 12)
        x = -.0185 + .0074 * k                                  # corde
        q = [p(-.33, x * 1.45, .0118), p(nm + .003, x, .0098), p(s, sg * .017, t + .008)]
        b.tube([tuple(v) for v in q], .0005 + .0002 * (5 - k) / 5, L, ARGENT if k > 2 else "#b98b4a", n=4)
    _sangle(b, "guitare", corps, .05, "#5b2f1d")
    return b


# ------------------------------------------------------------------ chant
def micro():
    """Micro à main sans fil, la grille devant les lèvres. Suit la main droite."""
    b = MeshBuf()
    o = LEVRES + (0, -.028, -.004)
    d = _unit((-.12, -.62, -.78))
    _revol(b, o, d, [(-.024, 0), (-.022, .012), (-.012, .022), (.002, .0245), (.004, .0255), (.009, .0255), (.011, .0245), (.022, .021), (.036, .0165)], L, "#8f9296", 24)
    _revol(b, o, d, [(.036, .0165), (.04, .0162), (.12, .0135), (.19, .0125), (.195, .0125), (.196, 0)], M, "#1b1b1e", 20)
    _revol(b, o, d, [(.196, .0125), (.215, .012), (.22, .009), (.22, 0)], M, "#26262b", 20)
    return b


def etui_ouvert():
    """Étui ouvert posé au sol, doublé de velours, avec billets et pièces : origine au sol, l'ouverture vers -y (le public)."""
    b = MeshBuf()
    noir, vel = "#1c1a19", "#6b1626"
    l, w, h, e = .36, .15, .09, .008
    for x0, x1, y0, y1, z0, z1 in ((-l, l, -w, w, 0, e), (-l, l, -w, -w + e, e, h), (-l, l, w - e, w, e, h), (-l, -l + e, -w, w, e, h), (l - e, l, -w, w, e, h)):
        b.box(F0, x0, x1, y0, y1, z0, z1, C, noir)
    b.box(F0, -l + e, l - e, -w + e, w - e, e, e + .012, M, vel)
    # couvercle relevé en arrière
    a = math.radians(108)
    v = np.array((0, math.cos(math.pi - a), math.sin(math.pi - a)))
    n = np.array((0, -v[2], v[1]))
    q = lambda x, s, t: tuple(np.array((x, w, h)) + v * s + n * t)
    for (x0, x1, s0, s1, t0, t1, col, mat) in ((-l, l, 0, 2 * w, -.045, -.037, noir, C), (-l + e, l - e, e, 2 * w - e, -.037, -.03, vel, M), (-l, l, 0, e, -.037, 0, noir, C), (-l, l, 2 * w - e, 2 * w, -.037, 0, noir, C),
                                               (-l, -l + e, 0, 2 * w, -.037, 0, noir, C), (l - e, l, 0, 2 * w, -.037, 0, noir, C)):
        c = [q(x, s, t) for t in (t0, t1) for x, s in ((x0, s0), (x1, s0), (x1, s1), (x0, s1))]
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            b.face([c[i] for i in f], mat, col)
    for x, y, r, z in ((-.18, -.02, .4, 0), (-.1, .04, -.7, 1), (.03, -.05, 1.2, 0), (.09, .05, .2, 1), (.2, .0, -.3, 0), (-.02, .03, 2.2, 2), (.16, -.07, .9, 1)):    # billets
        c, s = math.cos(r), math.sin(r)
        z = e + .0135 + .0015 * z
        f = [(x + c * u - s * t, y + s * u + c * t, z + (.004 if u * t > 0 else 0)) for u, t in ((-.078, -.033), (.078, -.033), (.078, .033), (-.078, .033))]
        b.face(f, M, "#8d9b7c", smooth=False)
        b.face(f[::-1], M, "#8d9b7c", smooth=False)
    for k in range(16):
        x, y = -.27 + .035 * k, .06 * math.sin(k * 2.4)
        _revol(b, (x, y, e + .012), (0, 0, 1), [(0, .012), (.0018, .012), (.002, 0)], L, "#b9b6ac" if k % 3 else "#b87a4a", 12)
    return b


INSTRUMENTS = {"trompette": trompette, "trombone": trombone, "trombone_coulisse": trombone_coulisse, "soubassophone": soubassophone,
               "baguette_d": lambda: _baguette(*BAG["R"]), "baguette_g": lambda: _baguette(*BAG["L"]), "mailloche": lambda: _baguette(*MAILLOCHE, .33, True),
               "tige": lambda: _baguette(*TIGE, .27), "micro": micro, "etui": etui_ouvert}
for _n, _f in (("saxophone", saxophone), ("tambour", tambour), ("grosse_caisse", grosse_caisse), ("guitare", guitare)):
    for _c in CORPS[A_SANGLE[_n]]:
        INSTRUMENTS[variante(_n, _c)] = lambda f=_f, c=_c: f(c)
