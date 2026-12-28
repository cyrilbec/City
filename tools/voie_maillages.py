"""Maillages de la voie d'un bloc à partir de son voie.npz (tools/socle_voie.py).

    blender -b --factory-startup --python-exit-code 1 -P tools/voie_maillages.py -- [--voie out/voie] [--blocs A1,B2 | --tous] [--refaire]

Écrit, dans <voie>/fbx : SM_voie_<bloc>.fbx (visible), SM_voiecol_<bloc>.fbx (collision simple), SM_gare_<nom>.fbx et
SM_voie_cremaillere.fbx (module de 1,2 m, à instancier : voie.npz, tableau « crem » = x, y, z, lacet, tangage).
Repère de chaque bloc : origine au coin sud-ouest, mètres, z en haut, comme les terrains de tools/socle_maillages.py.

<voie> peut être le dossier du socle (out/carte/socle). Incrémental : <voie>/maillages_voie.json garde, par bloc, l'empreinte
des données et du dessin ; un bloc inchangé n'est pas refait.

La géométrie elle-même n'utilise que numpy : bloc_maillage() sert aussi à tools/voie_controle.py.
"""
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
import voie_gares  # noqa: E402
import voie_geom as G  # noqa: E402
import socle_voie as sv  # noqa: E402
from voie_geom import COUL, Maillage, assises, hasard, teinte  # noqa: E402

RAIL_D = sv.ECART / 2 + 0.031            # axe d'un rail
Z_TRAV = 0.298                           # dessus des traverses au-dessus de la plate-forme
BUDGET_BLOC = 60000
BUDGET_ORDINAIRE = 25000


class Chemin:
    """Morceau de ligne : rangées [x, y, z, tx, ty, s]."""

    def __init__(s, a):
        a = np.asarray(a, float)
        s.s = a[:, 5]
        s.a = a
        s.s0, s.s1 = float(a[0, 5]), float(a[-1, 5])

    def at(s, t):
        """(position, tangente horizontale, gauche, pente) aux abscisses t (prolongé en ligne droite aux bouts)."""
        t = np.atleast_1d(np.asarray(t, float))
        v = np.stack([np.interp(t, s.s, s.a[:, k]) for k in range(5)], 1)
        T = v[:, 3:5] / np.linalg.norm(v[:, 3:5], axis=1)[:, None]
        T = np.column_stack([T, np.zeros(len(t))])
        bout = t - np.clip(t, s.s0, s.s1)
        k = np.clip(np.searchsorted(s.s, np.clip(t, s.s0, s.s1)), 1, len(s.s) - 1)
        g = (s.a[k, 2] - s.a[k - 1, 2]) / np.maximum(s.a[k, 5] - s.a[k - 1, 5], 1e-6)
        p = v[:, :3] + T * bout[:, None] + np.column_stack([np.zeros(len(t)), np.zeros(len(t)), g * bout])
        return p, T, np.column_stack([-T[:, 1], T[:, 0], T[:, 2]]), g

    def pt(s, t, d, z):
        """Points à l'abscisse t, d à gauche, z au-dessus de la plate-forme (tableaux diffusés)."""
        t, d, z = np.broadcast_arrays(np.asarray(t, float), np.asarray(d, float), np.asarray(z, float))
        p, _, N, _ = s.at(t.ravel())
        q = p + N * d.ravel()[:, None]
        q[:, 2] += z.ravel()
        return q.reshape(t.shape + (3,))

    def anneaux(s, ecart=0.008, maxi=4.0, mini=0.8, s0=None, s1=None):
        """Abscisses des sections : serrées dans les courbes (flèche <= ecart), bouts exacts."""
        s0 = s.s0 if s0 is None else s0
        s1 = s.s1 if s1 is None else s1
        n = max(2, int((s1 - s0) / 0.5) + 2)
        t = np.linspace(s0, s1, n)
        _, T, _, g = s.at(t)
        ang = np.unwrap(np.arctan2(T[:, 1], T[:, 0]))
        k = np.abs(np.gradient(ang, t)) + np.abs(np.gradient(g, t)) * 0.5 if n > 2 else np.zeros(n)
        res, i = [s0], 0
        for j in range(1, n):
            L = t[j] - res[-1]
            pas = min(maxi, max(mini, math.sqrt(8 * ecart / max(float(k[i:j + 1].max()), 1e-6))))
            if L >= pas - 0.25:
                res.append(float(t[j]))
                i = j
        if s1 - res[-1] > 0.05:
            if len(res) > 1 and s1 - res[-1] < 0.4:
                res.pop()
            res.append(s1)
        return np.array(res)

    def balayage(s, M, mat, t, profil, col, ferme=False):
        """Profil (k, 2) de (d, z) balayé aux abscisses t. Normale vers l'extérieur si le profil tourne de droite à gauche par le dessus."""
        profil = np.asarray(profil, float)
        n, k = len(t), profil.shape[-2]
        pr = np.broadcast_to(profil, (n, k, 2))
        R = s.pt(t[:, None], pr[..., 0], pr[..., 1])
        uvu = np.broadcast_to(t[:, None], (n, k + int(ferme)))
        P = np.concatenate([pr, pr[:, :1]], 1) if ferme else pr
        v = np.concatenate([np.zeros((n, 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2), 1)], 1)
        M.nappe(mat, R, col, ferme, np.stack([uvu, v], 2))


def gris(t, sel=0, pas=1.7):
    """Bruit doux -1..1 le long de la voie, le même des deux côtés d'une limite de bloc."""
    x = np.asarray(t, float) / pas
    i = np.floor(x)
    f = x - i
    f = f * f * (3 - 2 * f)
    return (hasard(i, sel) * (1 - f) + hasard(i + 1, sel) * f) * 2 - 1


def indices(t0, t1, pas, decal=0.5):
    """Abscisses (k + decal) * pas comprises dans [t0, t1[ : le même semis d'un morceau à l'autre."""
    k = np.arange(math.ceil(t0 / pas - decal - 1e-9), math.ceil(t1 / pas - decal - 1e-9))
    return k, (k + decal) * pas


# ------------------------------------------------------------------ voie courante
def ballast(M, ch, sol=None, genre="sol", maxi=2.0):
    t = ch.anneaux(0.02 if maxi <= 2 else 0.04, maxi)
    n = len(t)
    if genre == "tunnel":
        d = np.array([-2.33, -1.65, -1.05, -0.45, 0.45, 1.05, 1.65, 2.33])
        z = np.array([0.02, 0.09, 0.21, 0.19, 0.19, 0.21, 0.09, 0.02])
    elif genre == "arche":
        d = np.array([-2.16, -1.6, -1.1, -0.45, 0.45, 1.1, 1.6, 2.16])
        z = np.array([0.04, 0.12, 0.22, 0.20, 0.20, 0.22, 0.12, 0.04])
    else:
        d = np.array([-2.2, -1.68, -1.12, -0.45, 0.45, 1.12, 1.68, 2.2])
        z = np.array([-0.24, 0.07, 0.235, 0.20, 0.20, 0.235, 0.07, -0.24])
    D = np.tile(d, (n, 1))
    Z = np.tile(z, (n, 1))
    for j in range(len(d)):
        bord = j in (0, len(d) - 1)
        if genre == "sol":
            D[:, j] += gris(t, j, 1.3) * (0.22 if bord else 0.09) + gris(t, j + 20, 4.7) * (0.12 if bord else 0.0)
        Z[:, j] += gris(t, j + 40, 0.9) * (0.0 if bord and genre != "sol" else 0.03)
    if genre == "sol" and sol is not None:                     # les pieds du talus s'enfoncent dans le terrain
        Ds = np.array([-2.4, -1.2, 0.0, 1.2, 2.4])
        h = np.stack([np.interp(t, ch.s, sol[:, k]) for k in range(5)], 1)
        for j, k in ((0, 0), (len(d) - 1, 4)):
            Z[:, j] = np.minimum(h[:, k], 0.0) - 0.22
    R = ch.pt(t[:, None], D, Z)
    c = (hasard(np.round(t[:-1] * 50)[:, None] + np.arange(len(d) - 1) * 13.1, 3) - 0.5)
    tache = gris((t[:-1] + t[1:]) / 2, 77, 9.0)[:, None]
    col = np.asarray(COUL["ballast"])[None, None, :] * (1 + c[..., None] * 0.34 + tache[..., None] * 0.12)
    milieu = np.abs((d[:-1] + d[1:]) / 2)
    huile = np.clip(1.25 - milieu / 1.0, 0, 1)[None, :, None]                      # rouille et graisse tombées des trains
    col = col * (1 - huile * 0.42 * (1 - np.array((0.0, 0.14, 0.3))))
    M.nappe("voie_ballast", R, col)


def cailloux(M, ch, pas=0.9):
    """Quelques pierres roulées sur les épaulements."""
    k, t = indices(ch.s0, ch.s1, pas)
    if not len(k):
        return
    d = np.where(hasard(k, 1) < 0.5, -1.0, 1.0) * (1.3 + hasard(k, 2) * 0.85)
    z = np.interp(np.abs(d), [1.1, 1.68, 2.2], [0.235, 0.07, -0.2]) + 0.03
    c = ch.pt(t + (hasard(k, 3) - 0.5) * pas, d, z)
    r = 0.03 + hasard(k, 4) * 0.055
    a = hasard(k, 5) * 6.28
    base = [c + np.column_stack([np.cos(a + j * 2.094) * r, np.sin(a + j * 2.094) * r, -r * 0.3]) for j in range(3)]
    haut = c + np.column_stack([r * 0.2, -r * 0.1, r * 0.45])
    col = np.asarray(COUL["ballast"]) * (0.6 + hasard(k, 6)[:, None] * 0.55)
    for j in range(3):
        M.faces("voie_ballast", np.stack([base[j], base[(j + 1) % 3], haut], 1), col)


def traverses(M, ch, L=2.1, ligne=0, selles=True, clous=True, larg=0.22, ep=0.15, bouts=True):
    k, t = indices(ch.s0, ch.s1, sv.PAS_TRAVERSE)
    if not len(k):
        return
    kk = k + ligne * 100003
    n = len(k)
    lon = L + (hasard(kk, 1) - 0.5) * 0.14
    d = (hasard(kk, 2) - 0.5) * 0.08
    top = Z_TRAV + (hasard(kk, 3) - 0.5) * 0.014
    lg = larg * (0.88 + hasard(kk, 4) * 0.26)
    yaw = (hasard(kk, 5) - 0.5) * 0.05
    p, T, N, g = ch.at(t + (hasard(kk, 6) - 0.5) * 0.04)
    c, s_ = np.cos(yaw)[:, None], np.sin(yaw)[:, None]
    X = N * c + T * s_                                                  # longueur de la traverse
    Y = np.column_stack([T[:, 0], T[:, 1], g]) * c - N * s_
    Y /= np.linalg.norm(Y, axis=1)[:, None]
    Z = np.cross(X, Y)
    Z *= np.sign(Z[:, 2])[:, None]
    C = p + N * d[:, None]
    C[:, 2] += top - ep / 2
    clair = 0.55 + hasard(kk, 7) ** 1.5 * 1.25
    gris_ = hasard(kk, 8)[:, None] * 0.35
    col = np.asarray(COUL["traverse"]) * clair[:, None]
    col = col * (1 - gris_) + col.mean(1)[:, None] * gris_
    M.boites("voie_bois", C, X * (lon / 2)[:, None], Y * (lg / 2)[:, None], Z * ep / 2, col, "xXyYZ" if bouts else "yYZ")
    if selles:
        for cote in (-1, 1):
            base = p + N * (cote * RAIL_D)
            zz = top + 0.011
            def quad(dx0, dx1, ds, z):
                q = [base + N * dx0 - T * ds, base + N * dx1 - T * ds, base + N * dx1 + T * ds, base + N * dx0 + T * ds]
                P = np.stack(q, 1)
                P[..., 2] += z[:, None] + np.stack([-g * ds, -g * ds, g * ds, g * ds], 1)
                return P
            P = quad(-0.13, 0.13, 0.085, zz)
            M.faces("voie_metal", P[:, ::-1] if np.cross(P[0, 1] - P[0, 0], P[0, 2] - P[0, 0])[2] < 0 else P,
                    np.asarray(COUL["rouille"]) * (0.55 + hasard(kk, 9)[:, None] * 0.6))
            if clous:
                P = quad(cote * 0.072, cote * 0.108, 0.022, zz + 0.022)
                if np.cross(P[0, 1] - P[0, 0], P[0, 2] - P[0, 0])[2] < 0:
                    P = P[:, ::-1]
                M.faces("voie_metal", P, np.asarray(COUL["rouille"]) * 1.5)


def profil_rail(fin=True):
    """Champignon, âme et patin d'un rail, de droite à gauche par le dessus."""
    z = sv.RAIL_H
    pr = [(-0.056, z - 0.132), (-0.012, z - 0.112), (-0.012, z - 0.045), (-0.031, z - 0.033), (-0.029, z - 0.006), (-0.020, z),
          (0.020, z), (0.029, z - 0.006), (0.031, z - 0.033), (0.012, z - 0.045), (0.012, z - 0.112), (0.056, z - 0.132)]
    if not fin:
        pr = pr[:4] + pr[5:7] + pr[8:]
    col = []
    for i in range(len(pr) - 1):
        haut = min(pr[i][1], pr[i + 1][1]) > z - 0.02
        col.append(COUL["acier"] if haut else COUL["rouille"])
    return np.array(pr), np.array(col)


def rails(M, ch, fin=True, large=False):
    t = ch.anneaux(0.009 if fin else 0.028 if large else 0.014, 3.5 if fin else 8.0 if large else 5.0)
    pr, col = profil_rail(fin)
    for cote in (-1, 1):
        ch.balayage(M, "voie_metal", t, pr + (cote * RAIL_D, 0), col)
    k, s = indices(ch.s0, ch.s1, 9.0, 0.37)                              # éclisses à chaque joint
    if len(k):
        p, T, N, g = ch.at(s)
        T3 = np.column_stack([T[:, 0], T[:, 1], g])
        for cote in (-1, 1):
            C = p + N * (cote * (RAIL_D + 0.022))                           # côté extérieur
            C[:, 2] += sv.RAIL_H - 0.078
            M.boites("voie_metal", C, T3 * 0.22, N * 0.008, np.cross(T3, N) * 0.032, np.asarray(COUL["rouille"]) * 0.8,
                     "xXZ" + ("Y" if cote > 0 else "y"))


def cremaillere(M, ch, crem):
    """Âme continue de la crémaillère (les dents sont le module instancié)."""
    for i0, i1 in sv.plages(crem):
        s0, s1 = float(ch.s[i0]), float(ch.s[i1])
        if s1 - s0 < 1:
            continue
        t = ch.anneaux(0.012, 4.0, s0=s0, s1=s1)
        ch.balayage(M, "voie_metal", t, [(-0.075, 0.292), (-0.07, 0.355), (0.07, 0.355), (0.075, 0.292)],
                    np.array([COUL["rouille"], np.asarray(COUL["rouille"]) * 0.7, COUL["rouille"]]))


def module_cremaillere():
    """Deux barres dentées décalées d'un demi-pas (système Abt), 1,2 m, x le long de la voie, z = 0 à la plate-forme."""
    M = Maillage()
    L, pas = sv.L_MODULE, 0.12
    n = int(round(L / pas))
    for d, dec in ((-0.036, 0.0), (0.036, 0.5)):
        M.boite("voie_metal", (0, d, 0.385), L, 0.026, 0.06, np.asarray(COUL["rouille"]) * 0.9, faces="yYZ")
        x = -L / 2 + (np.arange(n) + 0.25 + dec * 0.98) * pas
        x = np.clip(x, -L / 2 + 0.033, L / 2 - 0.033)
        a, b, c, e = 0.033, 0.018, 0.013, 0.0
        for xi in x:
            z0, z1 = 0.415, sv.RAIL_H + 0.028
            v = lambda dx, dy, z: (xi + dx, d + dy, z)
            F = [[v(-a, -c, z0), v(a, -c, z0), v(b, -c, z1), v(-b, -c, z1)], [v(a, c, z0), v(-a, c, z0), v(-b, c, z1), v(b, c, z1)],
                 [v(-a, c, z0), v(-a, -c, z0), v(-b, -c, z1), v(-b, c, z1)], [v(a, -c, z0), v(a, c, z0), v(b, c, z1), v(b, -c, z1)],
                 [v(-b, -c, z1), v(b, -c, z1), v(b, c, z1), v(-b, c, z1)]]
            M.faces("voie_metal", np.array(F[:4]), np.asarray(COUL["rouille"]) * 0.85)
            M.faces("voie_metal", np.array(F[4:]), np.asarray(COUL["acier"]) * 0.8)
    for x in (-0.31, 0.29):                                        # coussinets sur les traverses
        M.boite("voie_metal", (x, 0, 0.33), 0.09, 0.2, 0.07, COUL["rouille"], faces="xXyYZ")
    return M


def poteaux(M, Mc, liste):
    """Ligne télégraphique (poteaux, traverses, isolateurs, fils qui pendent) et bornes de pente des sections à crémaillère."""
    for q in liste:
        p = np.asarray(q["p"], float)
        T = np.array((q["t"][0], q["t"][1], 0.0))
        N = np.array((-T[1], T[0], 0.0))
        rng = G.alea("poteau", q["k"], q["genre"])
        if q["genre"] == "depot":
            for couche in range(int(rng.integers(2, 5))):
                for i in range(5 - couche % 2):
                    c = p + N * ((i - 2) * 0.27 + (couche % 2) * 0.13) + (0, 0, 0.09 + couche * 0.17)
                    M.boite("voie_bois", c + T * float(rng.uniform(-0.12, 0.12)), 2.1, 0.23, 0.155, teinte(COUL["traverse"], 1, rng, 0.35)[0] * 1.5, x=T,
                            faces="xXyYZ")
            for e in (-0.9, -0.72):                                    # deux bouts de vieux rails rouillés
                M.poutre("voie_metal", p + T * -1.9 + N * e + (0, 0, 0.06), p + T * 1.7 + N * (e - 0.05) + (0, 0, 0.06), 0.07, 0.1,
                         np.asarray(COUL["rouille"]) * 1.3)
            Mc.boite("voie_collision", p + (0, 0, 0.3), 2.1, 1.3, 0.6, (1, 0, 1), x=T)
            continue
        if q["genre"] == "borne":
            M.boite("voie_pierre", p + (0, 0, 0.45), 0.22, 0.22, 1.0, COUL["pierre_claire"], x=T)
            M.boite("voie_peinture", p + (0, 0, 1.2), 0.07, 0.62, 0.34, COUL["blanc"], x=T)
            M.texte(q["texte"], p + (0, 0, 1.2) - T * 0.045, -N, (0, 0, 1), 0.2, COUL["noir"])
            continue
        H = 6.4 + float(rng.uniform(-0.3, 0.3))
        pench = N * float(rng.uniform(-0.12, 0.12)) + T * float(rng.uniform(-0.08, 0.08))
        sommet = p + (0, 0, H) + pench
        M.cylindre("voie_bois", p - (0, 0, 0.5), sommet, 0.14, 0.09, 6, teinte(COUL["traverse"], 1, rng, 0.25)[0] * 1.4, "b", COUL["coupe"])
        for dz, lg in ((0.22, 1.25), (0.62, 0.95)):
            c = sommet - (0, 0, dz)
            M.boite("voie_bois", c, 0.1, lg, 0.09, COUL["charpente"], x=T)
            for e in (-0.5, -0.3, 0.3, 0.5):
                M.boite("voie_glace", c + N * e * lg * 0.92 + (0, 0, 0.11), 0.07, 0.07, 0.13, (0.12, 0.3, 0.22), x=T, faces="xXyYZ")
        M.poutre("voie_metal", sommet - (0, 0, 0.55), sommet - (0, 0, 0.24) + N * 0.45, 0.03, 0.03, COUL["fer"], "yYzZ")
        M.poutre("voie_metal", sommet - (0, 0, 0.55), sommet - (0, 0, 0.24) - N * 0.45, 0.03, 0.03, COUL["fer"], "yYzZ")
        Mc.boite("voie_collision", p + (0, 0, 1.0), 0.3, 0.3, 2.0, (1, 0, 1))
        if q["suivant"]:
            s = np.asarray(q["suivant"], float) + (0, 0, H)
            for e in (-0.58, 0.58):
                a, b = sommet - (0, 0, 0.1) + N * e, s - (0, 0, 0.1) + N * e
                k = np.linspace(0, 1, 6)[:, None]
                P = a * (1 - k) + b * k
                P[:, 2] -= 0.55 * 4 * k[:, 0] * (1 - k[:, 0])
                F = np.stack([P[:-1], P[1:], P[1:] + (0, 0, 0.018), P[:-1] + (0, 0, 0.018)], 1)
                M.faces("voie_metal", F, COUL["fer"])
                M.faces("voie_metal", F[:, ::-1], COUL["fer"])


def refuge(M, Mc, ch, s, cote, fer, rng):
    """Plate-forme de garage en encorbellement sur un long viaduc, avec son tonneau d'eau contre l'incendie."""
    mat, col = ("voie_metal", COUL["fer"]) if fer else ("voie_bois", COUL["charpente"])
    for k in range(5):
        ds = -0.8 + k * 0.4
        M.poutre("voie_bois", ch.pt(s + ds, cote * 1.9, 0.26), ch.pt(s + ds, cote * 3.15, 0.26), 0.36, 0.06, teinte(COUL["planche"], 1, rng, 0.25)[0])
    for ds in (-0.95, 0.95):
        M.poutre(mat, ch.pt(s + ds, cote * 0.8, 0.16), ch.pt(s + ds, cote * 3.2, 0.16), 0.13, 0.14, col)
        M.poutre(mat, ch.pt(s + ds, cote * 3.0, 0.12), ch.pt(s + ds, cote * 1.1, -1.0), 0.09, 0.09, col)
        M.poutre(mat, ch.pt(s + ds, cote * 3.15, 0.2), ch.pt(s + ds, cote * 3.15, 1.35), 0.08, 0.08, col)
    for z in (0.8, 1.3):
        M.poutre(mat, ch.pt(s - 0.95, cote * 3.15, z), ch.pt(s + 0.95, cote * 3.15, z), 0.06, 0.06, col)
        for ds in (-0.95, 0.95):
            M.poutre(mat, ch.pt(s + ds, cote * 1.95, z), ch.pt(s + ds, cote * 3.15, z), 0.05, 0.05, col)
    voie_gares.tonneau(M, ch.pt(s + 0.45, cote * 2.75, 0.3), rng, 0.85, 0.28)
    Mc.poutre("voie_collision", ch.pt(s - 0.95, cote * 2.55, 0.2), ch.pt(s + 0.95, cote * 2.55, 0.2), 1.3, 0.2, (1, 0, 1))
    Mc.poutre("voie_collision", ch.pt(s - 0.95, cote * 3.2, 0.85), ch.pt(s + 0.95, cote * 3.2, 0.85), 0.1, 1.1, (1, 0, 1))


# ------------------------------------------------------------------ viaducs
def poutraison(M, Mc, ch, genre, detail=2):
    """Tablier d'un viaduc à claire-voie (bois, métal, pont bas) : longrines, plancher de service, garde-corps."""
    t = ch.anneaux((0.07, 0.045, 0.035)[detail], (9.0, 7.0, 5.0)[detail])
    fer = genre in ("metal", "grand")
    fond_p = -1.8 if genre == "grand" else -0.96                    # sous-face des poutres
    if detail and genre != "pont":
        k, s = indices(ch.s0, ch.s1, 42.0)
        for ki, si in zip(k, s):
            if ch.s0 + 1.2 < si < ch.s1 - 1.2:
                refuge(M, Mc, ch, float(si), 1 if ki % 2 else -1, fer, G.alea("refuge", int(ki)))
    if fer or genre == "pont":                                    # poutres à âme pleine
        for d in (-0.82, 0.82):
            col = COUL["fer_rouge"] if fer else COUL["fer"]
            ch.balayage(M, "voie_metal", t, [(d - 0.018, fond_p + 0.04), (d - 0.018, 0.11)], col)
            ch.balayage(M, "voie_metal", t, [(d + 0.018, 0.11), (d + 0.018, fond_p + 0.04)], col)
            for z0, z1 in ((fond_p, fond_p + 0.04), (0.11, 0.15)):
                if detail:
                    ch.balayage(M, "voie_metal", t, [(d - 0.16, z0), (d - 0.16, z1), (d + 0.16, z1), (d + 0.16, z0)], np.asarray(col) * 1.15, True)
                else:                                                    # semelles : la face visible et les chants
                    pr = [(d - 0.16, z1), (d - 0.16, z0), (d + 0.16, z0), (d + 0.16, z1)]
                    ch.balayage(M, "voie_metal", t, pr if z0 < -0.5 else pr[::-1], np.asarray(col) * 1.15)
        k, s = indices(ch.s0, ch.s1, 1.9 if detail == 2 else 3.8)
        if len(k):
            p, T, N, _ = ch.at(s)
            for d in (-0.82, 0.82):
                C = p + N * d
                C[:, 2] += (fond_p + 0.15) / 2
                M.boites("voie_metal", C, T * 0.02, N * 0.11, np.broadcast_to((0, 0, (0.11 - fond_p) / 2), p.shape),
                         np.asarray(COUL["fer_rouge"] if fer else COUL["fer"]) * 1.25, "xXyY")
            zc = fond_p + 0.11
            if detail == 2:                                                # croix de contreventement entre les deux poutres
                M.poutres("voie_metal", ch.pt(s, -0.8, zc), ch.pt(s + 0.95, 0.8, zc), 0.07, 0.03, COUL["fer"], "yYZ")
                M.poutres("voie_metal", ch.pt(s + 0.95, -0.8, zc), ch.pt(s, 0.8, zc), 0.07, 0.03, COUL["fer"], "yYZ")
    else:
        for d in (-RAIL_D - 0.02, RAIL_D + 0.02):                       # longrines : deux flancs et le dessous
            ch.balayage(M, "voie_bois", t, [(d + 0.16, 0.15), (d + 0.16, -0.24), (d - 0.16, -0.24), (d - 0.16, 0.15)], COUL["charpente"])
    for cote in (-1, 1):
        for j, (a, b) in enumerate(((1.52, 1.72), (1.75, 1.95)) if detail else ((1.52, 1.95),)):           # deux madriers de cheminement : dessus et chant
            pr = [(a, 0.296), (b, 0.296), (b, 0.232)]
            if cote < 0:
                pr = [(-b, 0.232), (-b, 0.296), (-a, 0.296)]
            ch.balayage(M, "voie_bois", t, pr, np.asarray(COUL["planche"]) * (0.75 + 0.3 * j))
        gd = cote * 0.93                                                      # contre-bois sur les traverses
        ch.balayage(M, "voie_bois", t, [(gd - 0.07, Z_TRAV), (gd - 0.07, Z_TRAV + 0.09), (gd + 0.07, Z_TRAV + 0.09), (gd + 0.07, Z_TRAV)],
                    COUL["charpente"])
        d = cote * 2.0
        k, s = indices(ch.s0, ch.s1, 2.4 if detail else 4.2)
        if len(k):
            p, T, N, _ = ch.at(s)
            C = p + N * d
            C[:, 2] += 0.72
            mat, col = ("voie_metal", COUL["fer"]) if fer else ("voie_bois", COUL["charpente"])
            larg = 0.035 if fer else 0.065
            M.boites(mat, C, T * larg, N * larg, np.broadcast_to((0, 0, 0.64), p.shape), col, "xXyY")
            M.poutres(mat, ch.pt(s, cote * 1.5, 0.19), ch.pt(s, cote * 2.03, 0.19), 0.14, 0.1, col, "yZz")      # console
        for z, h in ((0.82, 0.05), (1.34, 0.07)):
            mat, col = ("voie_metal", COUL["fer"]) if fer else ("voie_bois", np.asarray(COUL["charpente"]) * 1.15)
            h = h * (0.55 if fer else 1)
            ch.balayage(M, mat, t, [(d - h / 2, z - h), (d, z), (d + h / 2, z - h)], col, detail == 2)   # lisse à trois pans
    tc = ch.anneaux(0.05, 5.0)
    ch.balayage(Mc, "voie_collision", tc, [(-1.97, 0.0), (-1.97, 0.3), (1.97, 0.3), (1.97, 0.0)], (1, 0, 1))
    for d in (-1.99, 1.99):
        ch.balayage(Mc, "voie_collision", tc, [(d - 0.05, 0.3), (d - 0.05, 1.4), (d + 0.05, 1.4), (d + 0.05, 0.3)], (1, 0, 1))


def tablier_pierre(M, Mc, ch, detail=2):
    """Tablier des viaducs à arches : bandeau, parapets et couvertines."""
    t = ch.anneaux((0.03, 0.015, 0.01)[detail], (3.0, 1.9, 1.25)[detail])
    ton = 1 + (hasard(np.round(t[:-1] * 10), 61) - 0.5)[:, None, None] * 0.45
    for cote in (-1, 1):
        def pr(pts):
            return [(cote * d, z) for d, z in (pts if cote > 0 else pts[::-1])]
        # profil parcouru de l'intérieur vers l'extérieur par le dessus (côté gauche)
        ch.balayage(M, "voie_pierre", t, pr([(2.17, 0.0), (2.17, 0.86), (2.45, 0.86), (2.45, 0.42), (2.45, -0.02), (2.45, -0.62), (2.35, -0.62)]),
                    ton * np.array([COUL["pierre"]] * 6)[None])
        ch.balayage(M, "voie_pierre", t, pr([(2.11, 0.86), (2.11, 0.98), (2.53, 0.98), (2.53, 0.86), (2.11, 0.86)]),
                    COUL["pierre_claire"])
        ch.balayage(M, "voie_pierre", t, pr([(2.45, -0.05), (2.57, -0.05), (2.57, -0.22), (2.45, -0.22)]), COUL["pierre_claire"])
        for z in (0.42, -0.02) if detail else ():                        # joints d'assise en creux (traits d'ombre)
            ch.balayage(M, "voie_pierre", t, pr([(2.452, z - 0.012), (2.452, z + 0.012)])[::-1] if cote > 0 else pr([(2.452, z - 0.012), (2.452, z + 0.012)]),
                        COUL["mortier"])
        k, s = indices(ch.s0, ch.s1, 1.25)
        for j, z in enumerate((-0.24, 0.2, 0.64) if detail else ()):     # joints montants croisés
            if len(k):
                sj = s + (j % 2) * 0.62
                p, T, N, _ = ch.at(sj)
                C = p + N * (cote * 2.452)
                C[:, 2] += z
                M.boites("voie_pierre", C, T * 0.012, N * 0.004, np.broadcast_to((0, 0, 0.21), p.shape), COUL["mortier"], "Y" if cote > 0 else "y")
        ch.balayage(Mc, "voie_collision", ch.anneaux(0.05, 5.0), pr([(2.15, 0.0), (2.15, 1.1), (2.45, 1.1), (2.45, 0.0)]), (1, 0, 1))
        k, s = indices(ch.s0, ch.s1, 0.9 if detail == 2 else 1.8)          # modillons sous le bandeau
        if len(k):
            p, T, N, _ = ch.at(s)
            C = p + N * (cote * 2.5)
            C[:, 2] -= 0.33
            M.boites("voie_pierre", C, T * 0.11, N * 0.08, np.broadcast_to((0, 0, 0.11), p.shape), COUL["pierre_claire"],
                     "xXz" + ("Y" if cote > 0 else "y"))
        k, s = indices(ch.s0, ch.s1, 4.5, 0.2)                              # barbacanes qui ont taché le mur
        for si in s:
            M.cylindre("voie_metal", ch.pt(si, cote * 2.4, -0.02), ch.pt(si, cote * 2.68, -0.09), 0.065, 0.065, 6, COUL["rouille"], "b", COUL["suie"])
            F = ch.pt(np.array((si - 0.07, si + 0.07, si + 0.2, si - 0.2)), np.full(4, cote * 2.46), np.array((-0.2, -0.2, -1.5, -1.5)))
            M.faces("voie_pierre", F[None] if cote < 0 else F[None, ::-1], np.asarray(COUL["pierre"]) * 0.55)
    ch.balayage(Mc, "voie_collision", ch.anneaux(0.05, 5.0), [(-2.15, 0.0), (-1.2, 0.29), (1.2, 0.29), (2.15, 0.0)], (1, 0, 1))


def socle_pierre(M, C, lx, ly, z0, z1, T, N, rng):
    """Dé en pierre sous un poteau."""
    C = np.array((C[0], C[1], (z0 + z1) / 2))
    M.boite("voie_pierre", C, lx, ly, z1 - z0, teinte(COUL["pierre"], 1, rng)[0], x=T, faces="xXyY")
    M.boite("voie_pierre", (C[0], C[1], z1 + 0.05), lx + 0.14, ly + 0.14, 0.14, teinte(COUL["pierre_claire"], 1, rng)[0], x=T)


def pile_bois(M, Mc, ch, p, sol, solp):
    D = np.arange(-12.0, 12.01, 0.75)
    s = p["s"]
    rng = G.alea("pile", p["viaduc"], p["k"])
    pos, T, N, _ = ch.at(s)
    pos, T, N = pos[0], T[0], N[0]
    zt = -0.26                                                                  # dessous des longrines
    pied = lambda d, t_, b: d * t_ + math.copysign(b, t_)

    def terre(d, tab=None):
        return float(np.interp(d, D, sol if tab is None else tab))

    def dessus_socle(d, tab=None):
        z = terre(d, tab) + 0.5
        if p["eau"] is not None and terre(d, tab) < p["eau"]:
            z = p["eau"] + 0.65
        return min(z, zt - 0.3)

    def P(d, z, ds=0.0):
        return pos + N * d + T * ds + np.array((0, 0, z))
    col = lambda amp=0.2: teinte(COUL["charpente"], 1, rng, amp)[0]
    M.poutre("voie_bois", P(-1.95, zt - 0.17), P(1.95, zt - 0.17), 0.36, 0.34, col())            # chapeau
    colonnes = [(-0.62, 0.035), (0.62, 0.035), (-1.45, 0.17), (1.45, 0.17)]
    pieds = []
    for d0, fruit in colonnes:
        cote = math.copysign(1, d0)
        d_bas = d0
        for _ in range(4):
            z_bas = dessus_socle(d_bas)
            d_bas = d0 + cote * fruit * (zt - 0.34 - z_bas)
        M.poutre("voie_bois", P(d_bas, z_bas), P(d0, zt - 0.34), 0.3, 0.3, col())
        socle_pierre(M, P(d_bas, 0)[:2], 0.72, 0.72, pos[2] + terre(d_bas) - 0.9, pos[2] + z_bas, T, N, rng)
        pieds.append((d_bas, z_bas))
        Mc.poutre("voie_collision", P(d_bas, z_bas), P(d0, zt - 0.34), 0.3, 0.3, (1, 0, 1))

    def largeur(z, k):
        d0, fruit = colonnes[k]
        return d0 + math.copysign(fruit * max(zt - 0.34 - z, 0), d0)
    bas = max(z for _, z in pieds[2:])
    niveaux = [zt - 0.34]
    while niveaux[-1] - 4.6 > bas + 1.6:
        niveaux.append(niveaux[-1] - 4.6)
    niveaux.append(bas + 0.35)
    for z_h, z_b in zip(niveaux[:-1], niveaux[1:]):
        if z_h - z_b < 1.0:
            continue
        for face in (-0.2, 0.2):                                              # moises et croix de Saint-André sur les deux faces
            M.poutre("voie_bois", P(largeur(z_b, 2) - 0.15, z_b, face), P(largeur(z_b, 3) + 0.15, z_b, face), 0.09, 0.26, col())
            a, b = (2, 3) if face < 0 else (3, 2)
            M.poutre("voie_bois", P(largeur(z_b + 0.2, a), z_b + 0.2, face * 0.9), P(largeur(z_h - 0.2, b), z_h - 0.2, face * 0.9),
                     0.07, 0.22, col(0.25), "yYzZ")
    # longitudinales : vers la pile précédente
    if p["prec"] is not None:
        a0, Ta, Na, _ = ch.at(p["prec"])
        a0, Na = a0[0], Na[0]
        dz = pos[2] - a0[2]
        for k_niv, z in enumerate(niveaux[1:-1] or []):
            for i in (2, 3):
                d = largeur(z, i)
                z_a = z
                if solp is not None and terre(d, solp) > z_a - 0.2:
                    continue
                A = a0 + Na * d + np.array((0, 0, z_a))
                M.poutre("voie_bois", A, P(d, z), 0.1, 0.24, col(), "yYzZ")
        if len(niveaux) > 2 and p["k"] % 2 == 0:
            for z_h, z_b in zip(niveaux[:-1], niveaux[1:]):
                for i in (2, 3):
                    d = largeur(z_b, i)
                    A = a0 + Na * d + np.array((0, 0, z_b + 0.2))
                    if solp is not None and terre(d, solp) > z_b:
                        continue
                    M.poutre("voie_bois", A, P(largeur(z_h, i), z_h - 0.2), 0.08, 0.2, col(0.25), "yYzZ")
    # jambes de force sous les longrines
    for sens in (-1, 1):
        for d in (-RAIL_D, RAIL_D):
            M.poutre("voie_bois", P(d, zt - 1.6, sens * 0.18), P(d, zt - 0.02, sens * 1.7), 0.2, 0.18, col(), "yYzZ")
        M.poutre("voie_bois", P(-RAIL_D, zt - 0.02, sens * 1.0), P(RAIL_D, zt - 0.02, sens * 1.0), 0.14, 0.1, col(), "yYz")


def pile_metal(M, Mc, ch, p, sol, solp, detail=2):
    D = np.arange(-12.0, 12.01, 0.75)
    s = p["s"]
    rng = G.alea("pile", p["viaduc"], p["k"])
    pos, T, N, _ = ch.at(s)
    pos, T, N = pos[0], T[0], N[0]
    zt = -0.98
    fer, fer2 = COUL["fer_rouge"], COUL["fer"]
    terre = lambda d, tab=None: float(np.interp(d, D, sol if tab is None else tab))

    def P(d, z, ds=0.0):
        return pos + N * d + T * ds + np.array((0, 0, z))
    M.poutre("voie_metal", P(-1.35, zt - 0.16), P(1.35, zt - 0.16), 0.56, 0.32, fer)
    pieds = []
    for cote in (-1, 1):
        d0, fruit = cote * 0.95, 0.145
        d_bas = d0
        for _ in range(4):
            z_bas = terre(d_bas) + 0.8
            if p["eau"] is not None and terre(d_bas) < p["eau"]:
                z_bas = p["eau"] + 0.9
            z_bas = min(z_bas, zt - 0.6)
            d_bas = d0 + cote * fruit * (zt - 0.28 - z_bas)
        colonne(M, P(d_bas, z_bas), P(d0, zt - 0.28), T, detail, np.asarray(fer))
        for ds in (-1, 1):                                                  # aisseliers sous les poutres
            M.poutre("voie_metal", P(d0 * 1.08, zt - 2.0), P(d0 * 0.9, zt - 0.2, ds * 1.5), 0.1, 0.12, fer2, "yYzZ")
        z0, z1 = pos[2] + terre(d_bas) - 1.2, pos[2] + z_bas - 0.12
        if detail:
            socle_pierre(M, P(d_bas, 0)[:2], 1.5, 1.5, z0, z1, T, N, rng)
        else:
            M.boite("voie_pierre", (*P(d_bas, 0)[:2], (z0 + z1) / 2), 1.5, 1.5, z1 - z0, teinte(COUL["pierre"], 1, rng)[0], x=T, faces="xXyYZ")
        M.boite("voie_metal", P(d_bas, z_bas + 0.04), 0.6, 0.6, 0.1, fer2, x=T)
        pieds.append((d_bas, z_bas))
        Mc.poutre("voie_collision", P(d_bas, z_bas), P(d0, zt - 0.28), 0.4, 0.4, (1, 0, 1))
    larg = lambda z: 0.95 + 0.145 * max(zt - 0.28 - z, 0)
    bas = max(z for _, z in pieds)
    niveaux = [zt - 0.28]
    while niveaux[-1] - 6.0 > bas + 2.0:
        niveaux.append(niveaux[-1] - 6.0)
    niveaux.append(bas + 0.2)
    for z_h, z_b in zip(niveaux[:-1], niveaux[1:]):
        M.poutre("voie_metal", P(-larg(z_b), z_b), P(larg(z_b), z_b), 0.16, 0.2, fer)
        for a, b, e in ((-1, 1, 0.05), (1, -1, -0.05)):
            M.poutre("voie_metal", P(a * larg(z_b), z_b + 0.1, e), P(b * larg(z_h), z_h - 0.1, e), 0.09, 0.09, fer2, "yYzZ")
        M.boite("voie_metal", P(0, (z_b + z_h) / 2), 0.04, 0.34, 0.34, fer, x=T)          # gousset au croisement
    if p["prec"] is not None:
        a0, Ta, Na, _ = ch.at(p["prec"])
        a0, Na = a0[0], Na[0]
        tour = p["k"] % 2 == 1                                                             # une travée sur deux forme une tour
        for z_h, z_b in zip(niveaux[:-1], niveaux[1:]):
            for cote in (-1, 1):
                d = cote * larg(z_b)
                if solp is not None and terre(d, solp) > z_b - 0.2:
                    continue
                A = a0 + Na * d + np.array((0, 0, z_b))
                M.poutre("voie_metal", A, P(d, z_b), 0.14, 0.16, fer, "yYzZ" if detail else "yYZ")
                if tour:
                    B = a0 + Na * cote * larg(z_h) + np.array((0, 0, z_h - 0.2))
                    M.poutre("voie_metal", A + (0, 0, 0.2), P(cote * larg(z_h), z_h - 0.1), 0.08, 0.08, fer2, "yYzZ")
                    M.poutre("voie_metal", B, P(d, z_b + 0.1), 0.08, 0.08, fer2, "yYzZ" if detail else "yY")


def colonne(M, A, B, T, detail, col):
    """Montant composé : deux fers en U écartés le long de la voie, reliés par un treillis."""
    if not detail:
        M.poutre("voie_metal", A, B, 0.5, 0.4, col, "yYzZ")
        return
    for e in (-0.22, 0.22):
        M.poutre("voie_metal", A + T * e, B + T * e, 0.09, 0.34, col, "xXyYzZ" if detail == 2 else "yYzZ")
    L = float(np.linalg.norm(B - A))
    n = max(2, int(L / (0.62 if detail == 2 else 1.5)))
    k = np.linspace(0, 1, n + 1)[:, None]
    P = A + (B - A) * k + T * np.where(np.arange(n + 1) % 2, 0.19, -0.19)[:, None]
    u = (B - A) / L
    large = np.cross(u, T)
    large /= np.linalg.norm(large)
    for dehors in (-0.17, 0.17):                                                     # les deux faces du montant
        a, b = P[:-1] + large * dehors, P[1:] + large * dehors
        F = np.stack([a, b, b + u * 0.09, a + u * 0.09], 1)
        M.faces("voie_metal", F, col * 0.92)
        M.faces("voie_metal", F[:, ::-1], col * 0.92)


def pile_tour(M, Mc, ch, p, sol, solp, detail=2):
    """Une palée d'une tour du grand viaduc (deux palées à 10 m, reliées à tous les étages)."""
    D = np.arange(-12.0, 12.01, 0.75)
    rng = G.alea("tour", p["viaduc"], p["k"])
    pos, T, N, _ = ch.at(p["s"])
    pos, T, N = pos[0], T[0], N[0]
    zt = -1.82
    fer, fer2 = np.asarray(COUL["fer_rouge"]), np.asarray(COUL["fer"])
    d0, fruit, etage = 1.0, 0.155, 9.0
    terre = lambda d, tab=None: float(np.interp(d, D, sol if tab is None else tab))

    def pied(cote, tab=None):
        d = cote * d0
        for _ in range(5):
            z = min(terre(d, tab) + 1.3, zt - 1.5)
            if p["eau"] is not None and terre(d, tab) < p["eau"]:
                z = min(p["eau"] + 1.2, zt - 1.5)
            d = cote * (d0 + fruit * (zt - 0.45 - z))
        return d, z

    def P(d, z, ds=0.0):
        return pos + N * d + T * ds + np.array((0, 0, z))
    pieds = {c: pied(c) for c in (-1, 1)}
    larg = lambda z: d0 + fruit * max(zt - 0.45 - z, 0)
    M.poutre("voie_metal", P(-1.45, zt - 0.22), P(1.45, zt - 0.22), 0.7, 0.44, fer)                  # chevêtre
    for d in (-0.82, 0.82):
        M.boite("voie_metal", P(d, zt + 0.02), 0.5, 0.36, 0.08, fer2, x=T)                                # appuis des poutres
    for cote in (-1, 1):
        d, z = pieds[cote]
        colonne(M, P(d, z), P(cote * d0, zt - 0.4), T, detail, fer)
        g = terre(d)
        xy = P(d, 0)[:2]
        bas = pos[2] + g - 1.4
        haut = pos[2] + z - 0.14
        c_p = teinte(COUL["pierre"], 3, rng, 0.14)
        if detail:                                                             # socle : fût en assises puis dé de couronnement
            n = max(1, int((haut - bas - 0.5) / 0.55))
            for j in range(n):
                z0, z1 = bas + (haut - 0.35 - bas) * j / n, bas + (haut - 0.35 - bas) * (j + 1) / n
                w = 2.3 - 0.5 * j / max(n, 1)
                M.boite("voie_pierre", (*xy, (z0 + z1) / 2), w, w, z1 - z0 - 0.025, teinte(COUL["pierre"], 1, rng, 0.2)[0] * (0.75 if j == 0 else 1), x=T)
        else:
            M.boite("voie_pierre", (*xy, (bas + haut - 0.35) / 2), 2.0, 2.0, haut - 0.35 - bas, c_p[0], x=T, faces="xXyY")
        M.boite("voie_pierre", (*xy, haut - 0.17), 1.75, 1.75, 0.34, COUL["pierre_claire"], x=T)
        M.boite("voie_metal", P(d, z - 0.07), 0.8, 0.8, 0.14, fer2, x=T)
        Mc.poutre("voie_collision", P(d, z), P(cote * d0, zt - 0.4), 0.6, 0.6, (1, 0, 1))
        Mc.boite("voie_collision", (*xy, (bas + haut) / 2), 2.1, 2.1, haut - bas, (1, 0, 1), x=T)
    # étages : entretoises et croix dans le plan de la palée
    bas = max(z for _, z in pieds.values())
    niveaux = [zt - 0.45]
    while niveaux[-1] - etage > bas + 3.0:
        niveaux.append(niveaux[-1] - etage)
    niveaux.append(bas + 0.25)
    for z_h, z_b in zip(niveaux[:-1], niveaux[1:]):
        M.poutre("voie_metal", P(-larg(z_b), z_b), P(larg(z_b), z_b), 0.2, 0.26, fer)
        for a, b, e in ((-1, 1, 0.07), (1, -1, -0.07)):
            M.poutre("voie_metal", P(a * larg(z_b), z_b + 0.15, e), P(b * larg(z_h), z_h - 0.15, e), 0.085, 0.085, fer2, "yYzZ")
        M.boite("voie_metal", P(0, (z_b + z_h) / 2), 0.06, 0.4, 0.4, fer, x=T)
        if detail == 2:                                                          # goussets aux nœuds
            for cote in (-1, 1):
                M.boite("voie_metal", P(cote * (larg(z_b) - 0.2), z_b + 0.2), 0.05, 0.6, 0.55, fer, x=T, faces="xX")
    # entre les deux palées de la tour
    if p["double"]:
        a0, _, Na, _ = ch.at(p["prec"])
        a0, Na = a0[0], Na[0]
        for cote in (-1, 1):
            d_j, z_j = pied(cote, solp)
            Q = lambda z, cote=cote: a0 + Na * cote * larg(z) + np.array((0, 0, z))
            fond_t = max(pieds[cote][1], z_j) + 0.25
            nv = [z for z in niveaux[:-1] if z > fond_t + 3.0] + [fond_t]
            for z_h, z_b in zip(nv[:-1], nv[1:]):
                M.poutre("voie_metal", Q(z_b), P(cote * larg(z_b), z_b), 0.18, 0.22, fer, "yYzZ")
                M.poutre("voie_metal", Q(z_b + 0.15), P(cote * larg(z_h), z_h - 0.15), 0.08, 0.08, fer2, "yYzZ")
                M.poutre("voie_metal", Q(z_h - 0.15), P(cote * larg(z_b), z_b + 0.15), 0.08, 0.08, fer2, "yYzZ")
        M.poutre("voie_metal", a0 + np.array((0, 0, zt - 0.3)), P(0, zt - 0.3), 0.14, 0.2, fer)
    elif detail == 2:                                                            # échelle de visite sur un montant
        d, z = pieds[1]
        A, B = P(d, z + 0.3, -0.45), P(d0, zt - 0.4, -0.45)
        for e in (-0.02, 0.36):
            M.poutre("voie_metal", A + N * e, B + N * e, 0.04, 0.04, fer2, "xXyY")
        n = int(np.linalg.norm(B - A) / 0.42)
        k = np.linspace(0, 1, n)[:, None]
        Q = A + (B - A) * k
        M.boites("voie_metal", Q + N * 0.17, np.broadcast_to(N * 0.19, Q.shape), np.broadcast_to(T * 0.014, Q.shape),
                 np.broadcast_to((0, 0, 0.014), Q.shape), fer2, "yZ")


def pile_pierre(M, Mc, ch, p, sol, haut_de, larg=4.9, long=1.6, detail=2):
    """Pile en assises de pierre, avec fruit, chaperon et avant-becs dans l'eau."""
    D = np.arange(-12.0, 12.01, 0.75)
    rng = G.alea("pilep", p["viaduc"], p["k"])
    pos, T, N, _ = ch.at(p["s"])
    pos, T, N = pos[0], T[0], N[0]
    bas = float(np.min(sol[np.abs(D) <= 3.0])) - 0.8
    H = haut_de - bas
    if H < 0.4:
        return
    n = max(1, int(math.ceil(H / (0.8 if detail == 0 else 0.55))))
    for k in range(n):
        z0, z1 = bas + H * k / n, bas + H * (k + 1) / n
        fr = (haut_de - z1) * 0.03
        lx, ly = long + 2 * fr, larg + 2 * fr
        nb = 3
        coupes = np.linspace(-ly / 2, ly / 2, nb + 1)
        coupes[1:-1] += rng.uniform(-0.45, 0.45, nb - 1)
        for a, b in zip(coupes[:-1], coupes[1:]):
            e = rng.uniform(-0.02, 0.03)
            C = pos + N * (a + b) / 2 + np.array((0, 0, (z0 + z1) / 2))
            pied = np.array((0.62, 0.68, 0.56)) if z0 - bas < 2.0 and rng.random() < 0.55 else np.ones(3)          # mousse et humidité
            M.boite("voie_pierre", C, lx + e, b - a - 0.025, z1 - z0 - 0.02, teinte(COUL["pierre"], 1, rng)[0] * pied, x=T,
                    faces="xXyY" + ("Z" if k == n - 1 else ""))
        M.boite("voie_pierre", pos + np.array((0, 0, (z0 + z1) / 2)), lx - 0.12, ly - 0.12, z1 - z0, COUL["mortier"], x=T, faces="xXyY")
    M.boite("voie_pierre", pos + np.array((0, 0, haut_de - 0.1)), long + 0.3, larg + 0.25, 0.22, COUL["pierre_claire"], x=T)
    if larg > 4:                                                       # contreforts montant jusqu'au bandeau, socle élargi
        for cote in (-1, 1):
            C = pos + N * cote * 2.52
            M.boite("voie_pierre", C + (0, 0, (haut_de - 0.1) / 2), 0.9, 0.3, -haut_de - 0.1, np.asarray(COUL["pierre"]) * 1.08, x=T)
            M.boite("voie_pierre", C + N * cote * 0.04 + (0, 0, -0.14), 1.05, 0.42, 0.16, COUL["pierre_claire"], x=T)
        g = float(np.max(sol[np.abs(D) <= 3.0]))
        lx, ly, ht = long + 0.75, larg + 0.75, g + 0.7 - bas
        nk = max(1, int(math.ceil(ht / (0.6 if detail else 0.9))))
        for k in range(nk):
            z0, z1 = bas + ht * k / nk, bas + ht * (k + 1) / nk
            coupes = np.linspace(-ly / 2, ly / 2, 5 if detail else 3)
            coupes[1:-1] += rng.uniform(-0.4, 0.4, len(coupes) - 2)
            for a, b in zip(coupes[:-1], coupes[1:]):
                pied = np.array((0.6, 0.67, 0.52)) if k == 0 or rng.random() < 0.18 else np.ones(3)
                M.boite("voie_pierre", pos + N * (a + b) / 2 + (0, 0, (z0 + z1) / 2), lx + rng.uniform(-0.03, 0.04), b - a - 0.03, z1 - z0 - 0.03,
                        teinte(COUL["pierre"], 1, rng, 0.24)[0] * pied * 0.92, x=T, faces="xXyY")
            M.boite("voie_pierre", pos + (0, 0, (z0 + z1) / 2), lx - 0.1, ly - 0.1, z1 - z0, COUL["mortier"], x=T, faces="xXyY")
        M.boite("voie_pierre", pos + (0, 0, g + 0.78), long + 0.9, larg + 0.9, 0.18, COUL["pierre_claire"], x=T)
    if p["eau"] is not None and bas < p["eau"]:
        zc = min(p["eau"] + 0.8, haut_de - 0.3)
        for cote in (-1, 1):
            A = pos + N * cote * (larg / 2 + 0.05)
            B = pos + N * cote * (larg / 2 + 1.25)
            g, d = A - T * (long / 2 + 0.1), A + T * (long / 2 + 0.1)
            z = lambda q, h: q + np.array((0, 0, h))
            faces = [[z(g, bas), z(B, bas), z(B, zc), z(g, zc)], [z(B, bas), z(d, bas), z(d, zc), z(B, zc)]]
            P = np.array(faces if cote > 0 else [f[::-1] for f in faces])
            M.faces("voie_pierre", P, teinte(COUL["pierre"], 2, rng))
            T3 = np.array([[z(g, zc), z(B, zc), z(d, zc + 0.35)]] if cote > 0 else [[z(d, zc + 0.35), z(B, zc), z(g, zc)]])
            M.faces("voie_pierre", T3, COUL["pierre_claire"])
    Mc.boite("voie_collision", pos + np.array((0, 0, (bas + haut_de) / 2)), long + 0.1, larg + 0.1, H, (1, 0, 1), x=T)


def fonction_mur(ch, ref, mode, val, sens=1.0):
    """P(a, z, prof) d'un mur qui suit la voie : « travers » (face perpendiculaire, à l'abscisse val) ou « long » (à d = val)."""
    def P(a, z, prof):
        a, z, prof = np.broadcast_arrays(np.asarray(a, float), np.asarray(z, float), np.asarray(prof, float))
        if mode == "travers":                  # sens : +1 la face regarde vers les s croissants
            return ch.pt(val + sens * prof, sens * a, z + ref)
        s = val[0](a)                          # long : val = (s(a), d), face vers +d si sens > 0
        return ch.pt(s, val[1] + sens * prof, z + ref)
    return P


def culee(M, Mc, ch, c, rng):
    s0, s1 = ch.s0, ch.s1
    sens = c["sens"]
    devant = s1 if sens > 0 else s0
    bas = c["bas"] - 0.8
    haut = -0.02 if c["genre"] == "pierre" else -0.26
    if c["genre"] == "metal":
        haut = -0.98
    if haut - bas < 0.5:
        bas = haut - 0.8
    W = 2.55
    assise = 0.5
    assises(M, fonction_mur(ch, 0, "travers", devant, sens), -W, W, bas, haut, rng, assise, (0.8, 1.5))
    for cote in (-1, 1):                                             # flancs : visibles tout le long
        if cote > 0:
            P = fonction_mur(ch, 0, "long", (lambda a: -a, W), 1)
            assises(M, P, -s1, -s0, bas, haut, rng, assise, (0.8, 1.5))
        else:
            P = fonction_mur(ch, 0, "long", (lambda a: a, -W), -1)
            assises(M, P, s0, s1, bas, haut, rng, assise, (0.8, 1.5))
    bout = s0 + 0.35 if sens > 0 else s1 - 0.35                       # bornes de pierre à l'entrée du viaduc
    _, T, _, _ = ch.at(bout)
    for cote in (-1, 1):
        p = ch.pt(bout, cote * 2.35, 0.0)
        M.boite("voie_pierre", p + (0, 0, 0.45), 0.55, 0.55, 1.5, teinte(COUL["pierre"], 1, rng)[0], x=T[0])
        M.boite("voie_pierre", p + (0, 0, 1.28), 0.72, 0.72, 0.18, COUL["pierre_claire"], x=T[0])
        M.boite("voie_pierre", p + (0, 0, 1.48), 0.34, 0.34, 0.24, COUL["pierre_claire"], x=T[0])
    t = ch.anneaux(0.05, 2.0)
    ch.balayage(M, "voie_pierre", t, [(-W - 0.15, haut - 0.16), (-W - 0.15, haut), (W + 0.15, haut), (W + 0.15, haut - 0.16)],
                COUL["pierre_claire"])
    ch.balayage(Mc, "voie_collision", t, [(-W, bas), (-W, haut), (W, haut), (W, bas)], (1, 0, 1))


def arche(M, Mc, ch, a, detail=2):
    rng = G.alea("arche", a["viaduc"], round(a["a"], 1))
    s0, s1 = a["a"] + 0.8, a["b"] - 0.8
    c = s1 - s0
    if c < 2.0:
        return
    zc = -0.62                                                       # clef
    fleche = min(c / 2, max(0.5, zc - a["bas"] - 1.0))
    R = (c * c / 4 + fleche * fleche) / (2 * fleche)
    cz = zc - R
    zs = zc - fleche
    arc = lambda x: cz + np.sqrt(np.maximum(R * R - (x - c / 2) ** 2, 0))
    x = c / 2 - np.cos(np.linspace(0, math.pi, (11, 13, 17)[detail])) * c / 2
    W = 2.42
    Rv = np.stack([ch.pt(s0 + xi, np.array((W, W / 3, -W / 3, -W)), float(arc(xi))) for xi in x])
    M.nappe("voie_pierre", Rv, teinte(COUL["pierre"], (len(x) - 1) * 3, rng, 0.22).reshape(len(x) - 1, 3, 3) * 0.85)
    ang0 = math.asin(min(c / 2 / R, 1))
    n = max(7, int(R * 2 * ang0 / (0.8, 0.65, 0.55)[detail]) | 1)
    angles = np.linspace(-ang0, ang0, n + 1)
    for cote in (-1, 1):
        def P(aa, z, prof):
            aa, z, prof = np.broadcast_arrays(np.asarray(aa, float), np.asarray(z, float), np.asarray(prof, float))
            xx = c - aa if cote > 0 else aa
            return ch.pt(s0 + xx, cote * (W + prof), z)
        # claveaux
        for i in range(n):
            a0, a1 = angles[i] + 0.012 / R, angles[i + 1] - 0.012 / R
            re = R + (0.62 if i == n // 2 else 0.48)
            pts = [(c / 2 + R * math.sin(a0), cz + R * math.cos(a0)), (c / 2 + re * math.sin(a0), cz + re * math.cos(a0)),
                   (c / 2 + re * math.sin(a1), cz + re * math.cos(a1)), (c / 2 + R * math.sin(a1), cz + R * math.cos(a1))]
            voie_gares.prisme(M, "voie_pierre", pts[::-1], P, 0.09 if i != n // 2 else 0.14, -0.12, teinte(COUL["pierre_claire"], 1, rng)[0])

        def exclu(z, re=R + 0.5):
            if z >= cz + re:
                return None
            w = math.sqrt(max(re * re - (z - cz) ** 2, 0))
            return (c / 2 - w, c / 2 + w)
        aa = np.linspace(-0.8, c + 0.8, max(int(c / 0.45), 8))
        bas_t = np.where(np.abs(aa - c / 2) < c / 2, arc(np.clip(aa, 0, c)) + 0.3, zs)
        haut_t = np.full(len(aa), -0.05)
        Fd = np.stack([P(aa[:-1], bas_t[:-1], -0.015), P(aa[1:], bas_t[1:], -0.015), P(aa[1:], haut_t[1:], -0.015), P(aa[:-1], haut_t[:-1], -0.015)], 1)
        M.faces("voie_pierre", Fd, np.asarray(COUL["mortier"]) * 1.15)
        assises(M, P, -0.8, c + 0.8, zs, -0.05, rng, (0.75, 0.55, 0.42)[detail], ((1.4, 2.4), (0.9, 1.7), (0.6, 1.2))[detail], exclu=exclu,
                saillie=0.028, biseau=0.02, chants=((0,), (0, 2), (0, 1, 2, 3))[detail], fond=False,
                ton=lambda a, z: 1 - 0.3 * np.clip((z + 0.6) / 0.6, 0, 1)[:, None] * (gris(a + s0, 8, 0.9) > 0.1)[:, None])     # coulures sous le bandeau
    Mc.nappe("voie_collision", Rv[::4], (1, 0, 1))


# ------------------------------------------------------------------ tunnels
def tunnel(M, Mc, ch, bornes, num, detail=2):
    """Voûte vue de l'intérieur : pierre appareillée près des bouches, roche taillée au cœur des longs tunnels, suie à la clef."""
    r = sv.TUN_L / 2
    zn = sv.TUN_H - r
    prof = [(r, -0.3), (r, 0.7), (r, 1.9), (r, zn)]
    for a in np.linspace(0, math.pi, 11)[1:-1]:
        prof.append((r * math.cos(a), zn + r * math.sin(a)))
    prof += [(-r, zn), (-r, 1.9), (-r, 0.7), (-r, -0.3)]
    prof = np.array(prof)
    k = len(prof)
    t = ch.anneaux(0.016, 2.2)
    n = len(t)
    a0, a1 = bornes
    loin = np.minimum(t - a0, a1 - t)
    roche = np.clip((loin - 24.0) / 4.0, 0, 1)
    centre = np.array((0.0, 1.9))
    dirs = prof - centre
    dirs /= np.linalg.norm(dirs, axis=1)[:, None]
    jit = hasard(np.round(t * 20)[:, None] * 1.0 + np.arange(k) * 31.7, num)
    # toujours vers le dehors ; dans la partie maçonnée ce n'est que le fond des joints, derrière les pierres
    pr = prof[None] + dirs[None] * (0.045 * (1 - roche[:, None]) + jit * (0.01 + 0.52 * roche[:, None]))[..., None]
    R = ch.pt(t[:, None], pr[..., 0], pr[..., 1])
    zm = (prof[:-1, 1] + prof[1:, 1]) / 2
    noir = np.clip((zm - 3.3) / 1.7, 0, 1)
    u = (hasard(np.round(t[:-1] * 20)[:, None] + np.arange(k - 1) * 7.7, num + 3) - 0.5)
    rc = ((loin[:-1] + loin[1:]) / 2 > 26.0)
    base = np.where(rc[:, None, None], np.asarray(COUL["roche"])[None, None], np.asarray(COUL["mortier"])[None, None] * 0.8)
    col = base * (1 + u[..., None] * np.where(rc[:, None, None], 0.55, 0.36))
    suie = gris((t[:-1] + t[1:]) / 2, 5, 6.0)[:, None]
    fonce = np.clip(noir[None, :] * (1 + suie * 0.45), 0, 1)
    col = col * (1 - fonce[..., None]) + np.asarray(COUL["suie"])[None, None] * fonce[..., None]
    P = np.stack([R[:-1, :-1], R[1:, :-1], R[1:, 1:], R[:-1, 1:]], 2)
    for masque, mat in ((noir > 0.55, "voie_suie"), ((noir <= 0.55), None)):
        cols = np.flatnonzero(masque)
        if mat:
            M.faces(mat, P[:, cols].reshape(-1, 4, 3), col[:, cols].reshape(-1, 3))
        else:
            for m, matiere in ((rc, "voie_roche"), (~rc, "voie_pierre")):
                if m.any():
                    M.faces(matiere, P[m][:, cols].reshape(-1, 4, 3), col[m][:, cols].reshape(-1, 3))
    # pierres de la partie maçonnée, assises à joints croisés le long du profil
    arc = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(prof, axis=0).T))])
    cran = arc[-1] / round(arc[-1] / (0.5 if detail == 2 else 0.6 if detail == 1 else 0.75))
    long = (0.8, 1.4) if detail == 2 else (1.0, 1.8) if detail == 1 else (1.3, 2.2)
    rng_p = G.alea("voute", num, round(float(ch.s0), 1))
    quads = []                                                  # (t0, t1, s0, s1)
    for c in range(int(round(arc[-1] / cran))):
        t0 = float(ch.s0) - rng_p.uniform(0, long[0])
        while t0 < ch.s1:
            t1 = t0 + rng_p.uniform(*long)
            a, b = max(t0, float(ch.s0)), min(t1, float(ch.s1))
            t0 = t1
            if b - a > 0.15 and min((a + b) / 2 - a0, a1 - (a + b) / 2) <= 26.5:
                quads.append((a + 0.012, b - 0.012, c * cran + 0.012, (c + 1) * cran - 0.012))
    if quads:
        q = np.array(quads)
        tt = q[:, [0, 1, 1, 0]]
        ss = q[:, [2, 2, 3, 3]]
        x, z = np.interp(ss, arc, prof[:, 0]), np.interp(ss, arc, prof[:, 1])
        F = ch.pt(tt, x, z)
        zc = z.mean(1)
        fonce = np.clip(np.clip((zc - 3.3) / 1.7, 0, 1) * (1 + gris(tt.mean(1), 5, 6.0) * 0.45), 0, 1)[:, None]
        col_p = teinte(np.asarray(COUL["pierre"]) * 0.82, len(q), rng_p, 0.3)
        col_p = col_p * (1 - 0.3 * np.clip(1 - zc / 1.2, 0, 1))[:, None]                    # salpêtre et boue au pied
        col_p = col_p * (1 - fonce) + np.asarray(COUL["suie"])[None] * fonce
        noirci = zc > 4.2
        for m, matiere in ((noirci, "voie_suie"), (~noirci, "voie_pierre")):
            if m.any():
                M.faces(matiere, F[m], col_p[m])
    # banquettes et rigole au pied des murs
    for cote in (-1, 1):
        d = cote * (r - 0.11)
        ch.balayage(M, "voie_pierre", ch.anneaux(0.02, 3.0), [(d - 0.11, 0.0), (d - 0.11, 0.16), (d + 0.11, 0.16), (d + 0.11, 0.0)],
                    np.asarray(COUL["pierre"]) * 0.6)
    # arcs doubleaux de renfort en briques de pierre tous les 12 m dans la partie maçonnée, abris dans la roche
    ks, s = indices(ch.s0, ch.s1, 8.0)
    for si in s:
        if min(si - a0, a1 - si) < 1.5 or min(si - a0, a1 - si) > 26:
            continue
        inner = prof * np.array((1 - 0.09 / r, 1.0))
        inner[3:-3] = centre + (inner[3:-3] - centre) * (1 - 0.035)
        tt = np.array((si - 0.28, si + 0.28))
        ch.balayage(M, "voie_pierre", tt, inner, teinte(COUL["pierre"], k - 1, G.alea("arc", num, round(float(si), 1))) * (1 - noir[:, None] * 0.9))
        for e, sens in ((tt[0], -1), (tt[1], 1)):
            A, B = ch.pt(e, prof[:, 0], prof[:, 1]), ch.pt(e, inner[:, 0], inner[:, 1])
            F = np.stack([A[:-1], B[:-1], B[1:], A[1:]], 1)
            M.faces("voie_pierre", F[:, ::-1] if sens > 0 else F, np.asarray(COUL["pierre"]) * (1 - noir[:, None] * 0.9) * 0.9)
    ks, s = indices(ch.s0, ch.s1, 24.0)
    for ki, si in zip(ks, s):                                  # abris pour les poseurs : niche encadrée, liseré blanc délavé
        if min(si - a0, a1 - si) < 6 or si - 0.8 < ch.s0 or si + 0.8 > ch.s1:
            continue
        cote = 1 if ki % 2 else -1
        fond = cote * (r - 0.02)
        F = ch.pt(np.array((si - 0.55, si + 0.55, si + 0.55, si - 0.55)), np.full(4, fond), np.array((0.2, 0.2, 2.15, 2.15)))
        M.faces("voie_suie", F[None] if cote < 0 else F[None, ::-1], COUL["suie"])
        d = cote * (r - 0.08)
        for ds in (-0.66, 0.66):
            M.poutre("voie_pierre", ch.pt(si + ds, d, 0.0), ch.pt(si + ds, d, 2.15), 0.2, 0.16, np.asarray(COUL["pierre"]) * 0.8)
            M.poutre("voie_peinture", ch.pt(si + ds, cote * (r - 0.17), 0.5), ch.pt(si + ds, cote * (r - 0.17), 1.9), 0.07, 0.015,
                     np.asarray(COUL["blanc"]) * 0.75)
        M.poutre("voie_pierre", ch.pt(si - 0.8, d, 2.25), ch.pt(si + 0.8, d, 2.25), 0.2, 0.22, np.asarray(COUL["pierre"]) * 0.8)
    tc = ch.anneaux(0.06, 5.0)
    ch.balayage(Mc, "voie_collision", tc, [(-2.15, 0.0), (-1.2, 0.29), (1.2, 0.29), (2.15, 0.0)], (1, 0, 1))
    ch.balayage(Mc, "voie_collision", tc, [(r, -0.3), (r, zn), (r * 0.7, zn + r * 0.72), (0, sv.TUN_H), (-r * 0.7, zn + r * 0.72),
                                             (-r, zn), (-r, -0.3)], (1, 0, 1))


def portail(M, Mc, ch, p, grille, ailes, detail=2):
    """grille : hauteur du terrain retouché autour de la bouche, relative à la plate-forme (u = -11..9 m vers l'intérieur, d = -14..14 m)."""
    rng = G.alea("portail", p["tunnel"], p["bout"])
    face, sens = p["s"], p["sens"]
    z0 = p["xyz"][2]
    H = p["haut"]
    gauche, droite = p["gauche"], p["droite"]

    def terrain(u, d):
        u, d = np.broadcast_arrays(np.asarray(u, float), np.asarray(d, float))
        a = np.clip(u + 11.0, 0, grille.shape[0] - 1.001)
        b = np.clip((d + 14.0) * 2, 0, grille.shape[1] - 1.001)
        i, j = a.astype(int), b.astype(int)
        fa, fb = a - i, b - j
        return ((grille[i, j] * (1 - fb) + grille[i, j + 1] * fb) * (1 - fa)
                + (grille[i + 1, j] * (1 - fb) + grille[i + 1, j + 1] * fb) * fa)

    def eboulis(uu, dd, ray, enfonce):
        """Rochers tombés, seulement là où le terrain permet de les tenir (pas sur les parois)."""
        pente = np.maximum(np.abs(terrain(uu + 1, dd) - terrain(uu - 1, dd)), np.abs(terrain(uu, dd + 1) - terrain(uu, dd - 1))) / 2
        k = pente < 0.9
        if k.any():
            M.rochers(pt(uu[k], dd[k], terrain(uu[k], dd[k]) - ray[k] * (enfonce + 0.2 * pente[k])), ray[k], rng)

    def pt(u, d, z):
        u, d, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(d, float), np.asarray(z, float))
        q, _, N, _ = ch.at((face + sens * u).ravel())
        q = q + N * (d.ravel() * sens)[:, None]
        q[:, 2] = z0 + z.ravel()
        return q.reshape(u.shape + (3,))

    def devant(a, z, prof):                                   # a : vers la droite vu de face (d = -a)
        a, z, prof = np.broadcast_arrays(np.asarray(a, float), np.asarray(z, float), np.asarray(prof, float))
        return pt(-prof, -a, z)

    bord_d = float(np.clip(terrain(2.0, -droite) + 0.5, 3.6, H - 0.6))
    bord_g = float(np.clip(terrain(2.0, gauche) + 0.5, 3.6, H - 0.6))

    chants = (0, 1, 2, 3) if detail else (0, 2)

    def dessus(d):                                            # chaperon droit sur la voûte, rampants jusqu'aux bouts
        return np.interp(np.asarray(d, float), (-droite, -4.05, 4.05, gauche), (bord_d, H, H, bord_g))

    r, zn = sv.TUN_L / 2, sv.TUN_H - sv.TUN_L / 2
    re = r + 0.66
    sombre = lambda c, z: c * (1 - 0.62 * np.clip((z - 3.6) / 2.4, 0, 1))        # la fumée noircit la clef

    def exclu(z):
        if z < zn:
            return (-re, re)
        if z >= zn + re:
            return None
        w = math.sqrt(re * re - (z - zn) ** 2)
        return (-w, w)
    zt_bas = float(min(terrain(0.0, np.linspace(-droite, gauche, 25)).min() - 0.5, -0.6))
    assises(M, devant, -gauche, droite, zt_bas, H, rng, 0.58 if detail else 0.8, (0.9, 1.9) if detail else (1.4, 2.6), 0.09, COUL["pierre"], exclu,
            haut=lambda a: dessus(-a) - 0.3, couronne=0.32, coupes=(-4.05, 4.05), chants=chants,
            ton=lambda a, z: 1 - 0.28 * np.clip((z - (dessus(-a) - 1.6)) / 1.3, 0, 1)[:, None] * (gris(a * 3 + p["tunnel"], 11, 1.3) > -0.05)[:, None])
    # fond des joints : une maçonnerie sombre derrière les claveaux et les pieds-droits (sans elle on voit le jour entre les pierres), et le seuil
    fond_j = np.asarray(COUL["mortier"]) * 0.45
    for cote in (-1, 1):
        a0, a1 = sorted((cote * (r + 0.03), cote * (r + 1.5)))
        voie_gares.prisme(M, "voie_pierre", [(a0, -0.7), (a1, -0.7), (a1, zn), (a0, zn)], devant, -0.03, -0.45, fond_j)
    for i in range(10):
        t0, t1 = math.pi * i / 10, math.pi * (i + 1) / 10
        voie_gares.prisme(M, "voie_pierre", [(q * math.cos(t), zn + q * math.sin(t)) for q, t in ((r + 0.06, t0), (re + 0.55, t0), (re + 0.55, t1), (r + 0.06, t1))],
                          devant, -0.03, -0.45, fond_j)
    voie_gares.prisme(M, "voie_ballast", [(-r - 0.4, -0.8), (r + 0.4, -0.8), (r + 0.4, -0.31), (-r - 0.4, -0.31)], devant, 0.35, -2.4, np.asarray(COUL["mortier"]) * 0.6)
    # claveaux
    n = 15
    for i in range(n):
        t0, t1 = math.pi * i / n + 0.006, math.pi * (i + 1) / n - 0.006
        clef = i == n // 2
        ro = re + (0.36 if clef else 0.0)
        tm = (t0 + t1) / 2
        pts = [(r * math.cos(t0), zn + r * math.sin(t0)), (ro * math.cos(t0), zn + ro * math.sin(t0)),
               (ro * math.cos(tm), zn + ro * math.sin(tm)), (ro * math.cos(t1), zn + ro * math.sin(t1)),
               (r * math.cos(t1), zn + r * math.sin(t1)), (r * math.cos(tm), zn + r * math.sin(tm))]
        c = sombre(teinte(COUL["pierre_claire"], 1, rng, 0.14)[0], zn + re * math.sin(tm) - 0.3)
        voie_gares.prisme(M, "voie_pierre", pts, devant, 0.34 if clef else 0.2 + 0.03 * (i % 2), -0.5, c)
    # pieds-droits en besace
    nj = 7
    for k in range(nj):
        za, zb = -0.5 + (zn + 0.5) * k / nj, -0.5 + (zn + 0.5) * (k + 1) / nj
        for cote in (-1, 1):
            w = 0.66 if k % 2 else 0.98
            a0, a1 = sorted((cote * r, cote * (r + w)))
            voie_gares.prisme(M, "voie_pierre", [(a0, za + 0.012), (a1, za + 0.012), (a1, zb - 0.012), (a0, zb - 0.012)], devant,
                              0.17, -0.5, teinte(COUL["pierre_claire"], 1, rng, 0.14)[0])
    for cote in (-1, 1):                                     # impostes
        a0, a1 = sorted((cote * (r - 0.1), cote * (r + 1.05)))
        voie_gares.prisme(M, "voie_pierre", [(a0, zn - 0.08), (a1, zn - 0.08), (a1, zn + 0.2), (a0, zn + 0.2)], devant, 0.3, -0.3,
                          COUL["pierre_claire"])
    # pilastres
    for cote in (-1, 1):
        a0, a1 = sorted((cote * 3.3, cote * 4.05))
        assises(M, lambda a, z, prof: devant(a, z, np.asarray(prof) + 0.34), a0, a1, -0.6, H + 0.1, rng, 0.56, (0.75, 0.76), 0.05,
                np.asarray(COUL["pierre"]) * 1.12, fond=False, joint=0.02, chants=chants)
        for f in (a0, a1):
            voie_gares.prisme(M, "voie_pierre", [(f - 0.01, -0.6), (f + 0.01, -0.6), (f + 0.01, H + 0.1), (f - 0.01, H + 0.1)], devant, 0.33, 0.0,
                              np.asarray(COUL["pierre"]))
        voie_gares.prisme(M, "voie_pierre", [(a0 - 0.14, H + 0.1), (a1 + 0.14, H + 0.1), (a1 + 0.14, H + 0.42), (a0 - 0.14, H + 0.42)], devant,
                          0.52, -0.55, COUL["pierre_claire"])
        am = (a0 + a1) / 2
        pyr = devant(np.array((a0, a1, a1, a0, am)), np.array((H + 0.42,) * 4 + (H + 0.82,)), np.array((0.46, 0.46, -0.3, -0.3, 0.08)))
        M.faces("voie_pierre", np.array([[pyr[i], pyr[(i + 1) % 4], pyr[4]] for i in range(4)]), COUL["pierre"])
    # bandeau et plaque datée
    zb = zn + re + 0.42
    for i in range(6):
        a0, a1 = -3.3 + i * 1.1 + 0.01, -3.3 + (i + 1) * 1.1 - 0.01
        voie_gares.prisme(M, "voie_pierre", [(a0, zb), (a1, zb), (a1, zb + 0.24), (a0, zb + 0.24)], devant, 0.3, -0.1,
                          sombre(teinte(COUL["pierre_claire"], 1, rng, 0.1)[0], 4.6))
    zp = zb + 0.3
    if H - zp >= 0.55:
        voie_gares.prisme(M, "voie_pierre", [(-1.0, zp), (1.0, zp), (1.0, zp + 0.56), (-1.0, zp + 0.56)], devant, 0.2, -0.1,
                          np.asarray(COUL["pierre_claire"]) * 1.15)
        q = devant(np.array((0.0,)), np.array((zp + 0.28,)), np.array((0.215,)))[0]
        droite_v = devant(np.array((1.0,)), np.array((zp,)), np.array((0.0,)))[0] - devant(np.array((0.0,)), np.array((zp,)), np.array((0.0,)))[0]
        M.texte(p["date"], q, droite_v, (0, 0, 1), 0.44, COUL["suie"], "voie_suie")
    # dessus du chaperon : la suie au-dessus de la voûte, rigole
    # flancs du massif
    L = sv.L_MASSIF
    flancs = {}
    for cote, larg in ((-1, droite), (1, gauche)):
        hf = float(dessus(cote * larg))
        hb = max(float(terrain(L, cote * larg)) + 0.3, 2.0)
        flancs[cote] = (hf, hb)
        zf = float(min(terrain(np.linspace(0, L, 6), cote * (larg + 0.3)).min() - 0.5, -0.6))
        prof_haut = lambda u, hf=hf, hb=hb: hf + (np.clip(u, 0, L) / L) * (hb - hf)
        if cote < 0:
            P = lambda a, z, prof, w=larg: pt(a, -(w + np.asarray(prof)), z)
            assises(M, P, 0.0, L, zf, max(hf, hb), rng, 1.0, (1.6, 2.8), haut=lambda a, f=prof_haut: f(a), chants=chants)
        else:
            P = lambda a, z, prof, w=larg: pt(-np.asarray(a), w + np.asarray(prof), z)
            assises(M, P, -L, 0.0, zf, max(hf, hb), rng, 1.0, (1.6, 2.8), haut=lambda a, f=prof_haut: f(-a), chants=chants)
    # remblai rocheux sur le massif : couvre la voûte et les cases retirées, et se perd sous le versant
    u = np.concatenate([[0.45], np.linspace(0.9, L, (6, 10, 13)[detail]), [L + 1.4]])
    d = np.linspace(-droite, gauche, (15, 23, 31)[detail])
    U, D2 = u[:, None], d[None, :]
    sol = terrain(U, D2)
    cible = np.where(np.abs(D2) < 3.3, np.maximum(sol + 0.08, sv.TUN_H + 0.9), sol + 0.08)
    f = np.clip((U - 0.45) / 2.6, 0, 1)
    Z = dessus(D2) - 0.12 + (cible - dessus(D2) + 0.12) * f
    D3 = np.broadcast_to(D2, Z.shape)
    U3 = np.broadcast_to(U, Z.shape)
    bruit = (gris(D3 + U3 * 0.37, p["tunnel"] * 5 + 1, 2.3) * 0.45 + gris(U3 - D3 * 0.29, p["tunnel"] * 5 + 2, 1.4) * 0.35
             + (hasard(np.arange(Z.size), p["tunnel"] * 2 + (p["bout"] == "b")).reshape(Z.shape) - 0.5) * 0.3)
    Z = Z + bruit * (U > 0.5)
    Z = np.maximum(Z, np.where((np.abs(D2) < 2.9) & (U < L), sv.TUN_H + 0.45, -9.0))
    for col_b, cote in ((0, -1), (len(d) - 1, 1)):                              # bords latéraux : sous le haut des flancs
        hf, hb = flancs[cote]
        Z[1:, col_b] = np.minimum(Z[1:, col_b], hf + np.clip(u[1:] / L, 0, 1) * (hb - hf) - 0.12)
    Z[-1] = np.minimum(Z[-1], sol[-1] - 0.45)
    R = pt(U, D2, Z)
    col_r = teinte(COUL["roche"], (len(u) - 1) * (len(d) - 1), rng, 0.3)
    M.nappe("voie_roche", R, col_r.reshape(len(u) - 1, len(d) - 1, 3))
    nr = (14, 30, 46)[detail]
    iu, idd = rng.integers(1, len(u), nr), rng.integers(0, len(d), nr)
    ray = rng.uniform(0.18, 0.62, nr) * np.where(np.abs(d[idd]) < 3.0, 0.7, 1.0)
    M.rochers(pt(u[iu] + rng.uniform(-0.3, 0.3, nr), d[idd], Z[iu, idd] + ray * 0.1), ray, rng)
    # murs en aile, leur remblai jusqu'au talus
    ua = np.arange(0.0, 7.01, 0.5)
    for i, c in enumerate((-1, 1)):
        h = ailes[i].astype(float)
        dmur = lambda x, c=c: c * (3.3 + 0.14 * np.clip(x, 0, 7.0))
        if c > 0:       # a = u de -7 à 0 ; la face regarde la voie
            P = lambda a, z, prof, dm=dmur, c=c: pt(np.asarray(a), dm(-np.asarray(a)) - c * np.asarray(prof), z)
            a0, a1, haut = -7.0, 0.0, (lambda a, h=h: np.interp(-np.asarray(a), ua, h) - 0.28)
        else:
            P = lambda a, z, prof, dm=dmur, c=c: pt(-np.asarray(a), dm(np.asarray(a)) - c * np.asarray(prof), z)
            a0, a1, haut = 0.0, 7.0, (lambda a, h=h: np.interp(np.asarray(a), ua, h) - 0.28)
        pieds = np.minimum(np.minimum(terrain(-ua, dmur(ua)), terrain(-ua, dmur(ua) + c * 0.55)) - 0.5, -0.6)     # fondation
        bas = (lambda a, p=pieds, c=c: np.interp(-np.asarray(a) if c > 0 else np.asarray(a), ua, p))
        assises(M, P, a0, a1, float(pieds.min()), float(h.max()), rng, 0.62 if detail else 0.8, (1.0, 1.9) if detail else (1.4, 2.4), 0.09,
                haut=haut, bas=bas, couronne=0.28, chants=chants)
        larges = np.array((0.0, 0.6, 1.2, 1.9, 2.7, 3.6, 4.7, 6.0))             # remblai à 45° depuis la crête, jusqu'au terrain
        dd = (dmur(ua) + c * 0.55)[:, None] + c * larges
        uu = np.broadcast_to(-ua[:, None], dd.shape)
        sol_r = terrain(uu, dd)
        zr = np.maximum(sol_r - 0.12, h[:, None] - 0.12 - larges[None, :])
        zr[:, 1:-1] += (hasard(np.arange(zr[:, 1:-1].size), 71 + i).reshape(zr[:, 1:-1].shape) - 0.5) * 0.8      # enrochement, pas une dalle
        dd[:, 1:-1] += c * (hasard(np.arange(dd[:, 1:-1].size), 131 + i).reshape(dd[:, 1:-1].shape) - 0.5) * 0.45
        zr[:, -1] = np.minimum(sol_r[:, -1], zr[:, -1]) - 0.3
        bandes = pt(uu, dd, zr)                                                  # (u, d, 3)
        col_t = teinte(COUL["roche"], (len(ua) - 1) * (len(larges) - 1), rng, 0.34).reshape(len(ua) - 1, len(larges) - 1, 3)
        M.nappe("voie_roche", bandes if c < 0 else bandes[:, ::-1], col_t if c < 0 else col_t[:, ::-1])
        if detail:                                                               # moellons roulés sur l'enrochement
            nr = 16 if detail == 2 else 8
            ia, il = rng.integers(0, len(ua), nr), rng.integers(1, len(larges) - 1, nr)
            ray = rng.uniform(0.18, 0.45, nr)
            M.rochers(bandes[ia, il] + (0, 0, 0.04), ray, rng)
        dessous = pt(uu[-1], dd[-1], np.minimum(sol_r[-1], zr[-1]) - 0.6)
        F = np.stack([bandes[-1, :-1], bandes[-1, 1:], dessous[1:], dessous[:-1]], 1)
        M.faces("voie_roche", F, np.asarray(COUL["roche"]) * 0.9)
        M.faces("voie_roche", F[:, ::-1], np.asarray(COUL["roche"]) * 0.9)
        fin = pt(-7.35, dmur(7.0) + c * 0.2, 0.0)
        _, T, _, _ = ch.at(face - sens * 7.35)
        hf = float(h[-1])
        zp = float(min(terrain(-7.35, dmur(7.0) + c * 0.2) - 0.5, -0.6))
        M.boite("voie_pierre", fin + (0, 0, (hf + zp) / 2), 0.8, 0.95, hf - zp, teinte(COUL["pierre"], 1, rng)[0], x=T[0])
        M.boite("voie_pierre", fin + (0, 0, hf + 0.1), 0.95, 1.1, 0.2, COUL["pierre_claire"], x=T[0])
        Mc.poutres("voie_collision", pt(-ua[:-1:2], dmur(ua[:-1:2]) + c * 0.3, h[:-1:2] / 2), pt(-ua[2::2], dmur(ua[2::2]) + c * 0.3, h[2::2] / 2),
                   0.6, float(h.mean()), (1, 0, 1), "xXyYzZ")
        # éboulis au pied, posés sur le terrain
        nr = 7
        uu = -rng.uniform(0.6, 10.0, nr)
        dd = c * (3.3 + 0.14 * np.clip(-uu, 0, 7) + rng.uniform(0.9, 2.6, nr))
        ray = rng.uniform(0.15, 0.6, nr)
        eboulis(uu, dd, ray, 0.15)
        nr = 5
        uu = rng.uniform(0.2, L, nr)
        larg = droite if c < 0 else gauche
        dd = c * (larg + rng.uniform(0.1, 1.4, nr))
        ray = rng.uniform(0.35, 0.95, nr)
        eboulis(uu, dd, ray, 0.3)
    # collision : les deux côtés et le dessus du massif
    for c, larg in ((-1, droite), (1, gauche)):
        q = pt(np.array((0.0, L)), c * (r + larg) / 2, H / 2)
        Mc.poutre("voie_collision", q[0], q[1], larg - r, H + 0.6, (1, 0, 1))
    q = pt(np.array((0.0, L)), 0.0, (sv.TUN_H + H) / 2 + 0.2)
    Mc.poutre("voie_collision", q[0], q[1], sv.TUN_L, max(H - sv.TUN_H - 0.4, 0.4), (1, 0, 1))


def patine(M):
    """La ligne date des années 1890, le jeu est en 1926 : rouille en plaques sur le fer peint, bois grisé, peintures passées."""
    rouille = np.asarray(COUL["rouille"])
    for mat, lots in M.lots.items():
        for i, (P, uv, C) in enumerate(lots):
            c = P.mean(1)
            h = hasard(np.floor(c[:, 0] * 0.7) + np.floor(c[:, 1] * 0.7) * 57 + np.floor(c[:, 2] * 0.55) * 113, 91)
            fin = hasard(np.arange(len(P)) + len(lots) * 7 + i, 92)
            if mat == "voie_metal":
                w = (np.clip((h - 0.62) * 3.0, 0, 1) * (0.45 + 0.55 * fin))[:, None]
                w = w * (C[:, :1] < 0.2)                                        # pas l'acier poli des rails
                C = C * (1 - w) + rouille * (0.8 + 0.6 * h[:, None]) * w
            elif mat in ("voie_bois", "voie_peinture", "voie_toit"):
                g = C.mean(1, keepdims=True)
                w = (0.12 + 0.4 * h ** 2)[:, None] * (1.0 if mat == "voie_bois" else 0.6)
                C = C * (1 - w) + g * np.array((1.12, 1.1, 1.05)) * w
            lots[i] = (P, uv, C)


def herbes(M, ch, sol, maxi=1.5):
    """Touffes d'herbe sèche au pied du ballast."""
    k, t = indices(ch.s0, ch.s1, maxi)
    if not len(k):
        return
    for cote in (-1, 1):
        sel = hasard(k, 31 + cote) > 0.45
        if not sel.any():
            continue
        kk, tt = k[sel], t[sel] + (hasard(k[sel], 33) - 0.5) * maxi
        base = ch.pt(tt, cote * (1.85 + hasard(kk, 34 + cote) * 0.75), 0.0)
        n = 9
        graine = np.arange(len(base) * n) + kk[0] * n
        ang = hasard(graine, 35).reshape(len(base), n) * 2 * math.pi
        h = 0.07 + hasard(graine, 36).reshape(len(base), n) * 0.2
        r = hasard(graine, 37).reshape(len(base), n) * 0.16
        d = np.stack([np.cos(ang), np.sin(ang), np.zeros_like(ang)], -1)
        pied = base[:, None] + d * r[..., None] - np.array((0, 0, 0.03))
        larg = np.stack([-d[..., 1], d[..., 0], np.zeros_like(ang)], -1) * 0.014
        coude = pied + d * (h * 0.3)[..., None] + np.array((0, 0, 1.0)) * (h * 0.8)[..., None]
        pointe = coude + d * (h * 0.55)[..., None] + np.array((0, 0, 1.0)) * (h * 0.15)[..., None]
        F = np.concatenate([np.stack([pied - larg, pied + larg, coude], 2).reshape(-1, 3, 3),
                            np.stack([coude, pied + larg, pointe], 2).reshape(-1, 3, 3)])
        col = np.asarray((0.42, 0.33, 0.12)) * (0.55 + hasard(np.arange(len(F)), 38)[:, None] * 0.8)
        M.faces("voie_peinture", F, col)
        M.faces("voie_peinture", F[:, ::-1], col)


def eclisses(M, ch, detail=2, pas=9.0):
    """Joints de rails : éclisses boulonnées des deux côtés de l'âme et trait du joint."""
    k, t = indices(ch.s0, ch.s1, pas)
    if not len(k):
        return
    p, T, N, g = ch.at(t)
    Tg = np.column_stack([T[:, 0], T[:, 1], g])
    fer = np.asarray(COUL["rouille"])
    for cote in (-1, 1):
        base = p + N * (cote * RAIL_D)
        for e in (-0.022, 0.022):
            C = base + N * e
            C[:, 2] += sv.RAIL_H - 0.068
            M.boites("voie_metal", C, Tg * 0.24, N * 0.011, np.broadcast_to((0, 0, 0.032), p.shape), fer * 0.8, "xXyYZ")
            for ds in (-0.17, -0.06, 0.06, 0.17) if detail == 2 else ():
                B = C + Tg * ds + N * (e * 0.75)
                M.boites("voie_metal", B, Tg * 0.014, N * 0.012, np.broadcast_to((0, 0, 0.014), p.shape), fer * 1.6, "xXZ" + ("Y" if e > 0 else "y"))
        C = base.copy()
        C[:, 2] += sv.RAIL_H + 0.0015
        F = np.stack([C - Tg * 0.006 - N * 0.028, C + Tg * 0.006 - N * 0.028, C + Tg * 0.006 + N * 0.028, C - Tg * 0.006 + N * 0.028], 1)
        M.faces("voie_suie", F, COUL["suie"])


# ------------------------------------------------------------------ un bloc
def bloc_maillage(meta, tab, sans_gares=False):
    """(maillage visible, maillage de collision, {nom de gare: (maillage, collision)}), au détail le plus fin qui tient le budget."""
    budget = BUDGET_BLOC if meta["portails"] or meta["piles"] or meta["culees"] or meta.get("arches") else BUDGET_ORDINAIRE
    d = dict(voie=2, tun=2, pont=2, tour=2, bouts=1)
    reductions = iter(REDUCTIONS)
    while True:
        M, Mc = _bloc(meta, tab, d)
        if M.triangles() <= budget:
            break
        suivant = next(reductions, None)
        while suivant and not _present(meta, suivant[0]):          # inutile de rebâtir pour une famille absente
            suivant = next(reductions, None)
        if not suivant:
            break
        d[suivant[0]] = suivant[1]
    patine(M)
    meta["detail"] = d
    gares = {}
    if not sans_gares:
        for g in meta["gares"]:
            gares[g["nom"]] = voie_gares.gare(g, tab[g["cle"] + "_chemin"], tab[g["cle"] + "_sol"].astype(float))
            patine(gares[g["nom"]][0])
    return M, Mc, gares


REDUCTIONS = (("voie", 1), ("tun", 1), ("pont", 1), ("voie", 0), ("tun", 0), ("tour", 1), ("pont", 0), ("tour", 0), ("bouts", 0))


def _present(meta, famille):
    if famille == "tun":
        return bool(meta["portails"]) or any(s["type"] == "tunnel" for s in meta["sections"])
    if famille == "tour":
        return any(p["genre"] == "grand" for p in meta["piles"])
    if famille == "pont":
        return bool(meta["piles"]) or any(s["type"] == "viaduc" for s in meta["sections"])
    return True


def _bloc(meta, tab, d):
    """d : niveau de détail (0 à 2) par famille (voie, tunnel et portails, ouvrages, tours du grand viaduc)."""
    detail = d["voie"]
    M, Mc = Maillage(), Maillage()
    chemins = {s["cle"]: Chemin(tab[s["cle"]]) for s in meta["sections"]}
    for s in meta["sections"]:
        ch = chemins[s["cle"]]
        if ch.s1 - ch.s0 < 0.05:
            continue
        genre = s["type"]
        sol = tab.get(s["cle"] + "_sol")
        v = s["viaduc"]
        ouvert = genre == "viaduc" and v["genre"] != "pierre"
        if genre == "sol":
            ballast(M, ch, sol, "sol", 2.0 if detail else 3.2)
            if detail:
                cailloux(M, ch, 0.8 if detail == 2 else 2.6)
            if detail == 2:
                herbes(M, ch, sol)
            ch.balayage(Mc, "voie_collision", ch.anneaux(0.06, 5.0), [(-2.15, 0.0), (-1.2, 0.29), (1.2, 0.29), (2.15, 0.0)], (1, 0, 1))
        elif genre == "tunnel":
            ballast(M, ch, None, "tunnel", 2.0 if detail else 3.2)
            t = next(p for p in BORNES[meta["bloc"]] if p[0] == s["cle"])
            tunnel(M, Mc, ch, (t[1], t[2]), s["tunnel"], d["tun"])
        elif v["genre"] == "pierre":
            ballast(M, ch, None, "arche")
            tablier_pierre(M, Mc, ch, d["pont"])
        else:
            poutraison(M, Mc, ch, v["genre"], d["pont"])
        traverses(M, ch, 3.05 if ouvert else 2.1, s["ligne"], selles=genre != "tunnel" and detail > 0, clous=detail == 2 and genre != "tunnel",
                  larg=0.26 if ouvert else 0.22, ep=0.17 if ouvert else 0.15, bouts=ouvert or bool(d.get("bouts", 1)))
        rails(M, ch, detail == 2, detail == 0)
        if detail:
            eclisses(M, ch, detail)
        crem = tab[s["cle"] + "_crem"]
        if crem.any():
            cremaillere(M, ch, crem.astype(bool))
    for p in meta["portails"]:
        ch = Chemin(tab[p["cle"]])
        portail(M, Mc, ch, p, tab[p["cle"] + "_grille"].astype(float), tab[p["cle"] + "_ailes"], d["tun"])
    for p in meta["piles"]:
        ch = Chemin(tab[p["cle"]])
        sol, solp = tab[p["cle"] + "_sol"].astype(float), tab.get(p["cle"] + "_solp")
        solp = None if solp is None else solp.astype(float)
        if p["genre"] == "grand":
            pile_tour(M, Mc, ch, p, sol, solp, d["tour"])
        elif p["genre"] == "bois":
            pile_bois(M, Mc, ch, p, sol, solp)
        elif p["genre"] == "metal":
            pile_metal(M, Mc, ch, p, sol, solp, d["pont"])
        else:
            D = np.arange(-12.0, 12.01, 0.75)
            if p["genre"] == "pont":
                pile_pierre(M, Mc, ch, p, sol, -0.26, 3.6, 1.3, d["pont"])
            else:
                # naissance de la plus basse des deux arches voisines
                zs = []
                for a, b in ((p["avant"], p["s"]), (p["s"], p["apres"])):
                    c = b - a - 1.6
                    if c >= 2:
                        fl = min(c / 2, max(0.5, -0.62 - float(np.min(sol[9:24])) - 1.0))
                        zs.append(-0.62 - fl)
                pile_pierre(M, Mc, ch, p, sol, (min(zs) if zs else -0.6) + 0.02, detail=d["pont"])
    for a in meta.get("arches", []):
        arche(M, Mc, Chemin(tab[a["cle"]]), a, d["pont"])
    poteaux(M, Mc, meta.get("poteaux", []))
    for c in meta["culees"]:
        ch = Chemin(tab[c["cle"]])
        culee(M, Mc, ch, c, G.alea("culee", c["viaduc"], c["sens"]))
    return M, Mc


BORNES = {}


def lire_bloc(dossier_voie, ident):
    meta, tab = sv.lire_npz(Path(dossier_voie) / "blocs" / ident / "voie.npz")
    return meta, tab


def bornes_tunnels(dossier_voie):
    """Abscisses des bouches de chaque tunnel (rassemblées de tous les blocs) : la voûte change de matière avec la distance."""
    ext = {}
    metas = {}
    for f in sorted((Path(dossier_voie) / "blocs").glob("*/voie.npz")):
        z = np.load(f)
        meta = json.loads(bytes(z["meta"]).decode("utf-8"))
        metas[meta["bloc"]] = meta
        for s in meta["sections"]:
            if s["type"] == "tunnel":
                e = ext.setdefault(s["tunnel"], [1e18, -1e18])
                e[0], e[1] = min(e[0], s["s0"]), max(e[1], s["s1"])
    BORNES.clear()
    for ident, meta in metas.items():
        BORNES[ident] = [(s["cle"], *ext[s["tunnel"]]) for s in meta["sections"] if s["type"] == "tunnel"]
    return ext


def nom_fichier(texte):
    return "".join(c if c.isalnum() else "_" for c in texte)


# ------------------------------------------------------------------ Blender
def objet_blender(nom, M, matieres=None):
    """Objet Blender d'un Maillage : un emplacement par matière, UV0 en mètres, couleur « Col » par facette."""
    import bpy
    lots = M.tout()
    noms = sorted({mat for mat, _ in lots})
    V, boucles, tailles, idx, uvs, cols = [], [], [], [], [], []
    base = 0
    for (mat, k), (P, uv, C) in sorted(lots.items()):
        m = len(P)
        V.append(P.reshape(-1, 3))
        boucles.append(np.arange(base, base + m * k, dtype=np.int32))
        base += m * k
        tailles.append(np.full(m, k, np.int32))
        idx.append(np.full(m, noms.index(mat), np.int32))
        uvs.append(uv.reshape(-1, 2))
        c = np.ones((m * k, 4), np.float32)
        c[:, :3] = np.clip(np.repeat(C, k, 0), 0, 1)
        cols.append(c)
    me = bpy.data.meshes.new(nom)
    V, boucles, tailles = np.concatenate(V), np.concatenate(boucles), np.concatenate(tailles)
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", V.astype(np.float32).ravel())
    me.loops.add(len(boucles))
    me.loops.foreach_set("vertex_index", boucles)
    me.polygons.add(len(tailles))
    me.polygons.foreach_set("loop_start", (np.cumsum(tailles) - tailles).astype(np.int32))
    for mat in noms:
        mm = bpy.data.materials.get(mat) or bpy.data.materials.new(mat)
        me.materials.append(mm)
    me.polygons.foreach_set("material_index", np.concatenate(idx))
    me.update(calc_edges=True)
    me.uv_layers.new(name="UV0").data.foreach_set("uv", np.concatenate(uvs).astype(np.float32).ravel())
    me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.concatenate(cols).ravel())
    ob = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def texte_blender(t):
    import bpy
    from mathutils import Matrix, Vector
    texte, centre, d, h, taille, mat, col, largeur = t
    cu = bpy.data.curves.new("t", "FONT")
    cu.body = texte
    cu.size = taille
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.extrude = 0.008
    cu.resolution_u = 2
    ob = bpy.data.objects.new("t", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    n = np.cross(d, h)
    xs = [v.co.x for v in me.vertices]
    if not xs:
        return None
    w = max(xs) - min(xs)
    k = min(1.0, largeur / w) if largeur and w > 0 else 1.0
    R = Matrix(((d[0] * k, h[0], n[0], centre[0]), (d[1] * k, h[1], n[1], centre[1]), (d[2] * k, h[2], n[2], centre[2]), (0, 0, 0, 1)))
    me.transform(R)
    mm = bpy.data.materials.get(mat) or bpy.data.materials.new(mat)
    me.materials.clear()
    me.materials.append(mm)
    c = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    c.data.foreach_set("color", np.tile(np.array((*col, 1), np.float32), len(me.loops)))
    if me.uv_layers:
        me.uv_layers[0].name = "UV0"
    else:
        me.uv_layers.new(name="UV0")
    o = bpy.data.objects.new("t", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def objets_complets(nom, M):
    """L'objet du maillage, textes fondus dedans."""
    import bpy
    ob = objet_blender(nom, M)
    autres = [o for o in (texte_blender(t) for t in M.textes) if o]
    if autres:
        for o in bpy.context.scene.collection.objects:
            o.select_set(o in autres or o == ob)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.join()
    return ob


OPTIONS_FBX = dict(use_selection=True, use_visible=False, use_active_collection=False, global_scale=1.0, apply_unit_scale=True,          # ceux de socle_maillages
                   apply_scale_options="FBX_SCALE_NONE", object_types={"MESH"}, use_mesh_modifiers=True, mesh_smooth_type="FACE",
                   use_mesh_edges=False, use_triangles=False, use_tspace=False, colors_type="LINEAR", prioritize_active_color=False,
                   add_leaf_bones=False, bake_anim=False, axis_forward="-Y", axis_up="Z", path_mode="STRIP", embed_textures=False,
                   use_custom_props=False, bake_space_transform=False)


def exporter(objets, chemin):
    import bpy
    for o in bpy.context.scene.collection.objects:
        o.select_set(o in objets)
    bpy.context.view_layer.objects.active = objets[0]
    chemin.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=str(chemin), **OPTIONS_FBX)


def vider():
    import bpy
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def main():
    import argparse
    import time
    a = argparse.ArgumentParser()
    a.add_argument("--voie", default=str(RACINE / "out" / "voie"))
    a.add_argument("--blocs", default="")
    a.add_argument("--tous", action="store_true")
    a.add_argument("--refaire", action="store_true", help="refait aussi les blocs dont ni les données ni le dessin n'ont changé")
    o = a.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    voie = Path(o.voie)
    man = json.loads((voie / "manifeste.json").read_text(encoding="utf-8"))["blocs"]
    ids = [b for b in o.blocs.split(",") if b] if o.blocs else (sorted(man) if o.tous else [])
    ids = [b for b in ids if (voie / "blocs" / b / "voie.npz").exists()]       # accepte aussi le dossier du socle (out/carte/socle)
    bornes_tunnels(voie)
    memoire = voie / "maillages_voie.json"                       # pas maillages.json : celui de socle_maillages vit dans le même dossier
    dessin = hashlib.sha1(b"".join((RACINE / f).read_bytes() for f in
                                   ("tools/voie_maillages.py", "tools/voie_geom.py", "tools/voie_gares.py", "tools/voie_gare_ville.py", "monde/commun/voie.json") if (RACINE / f).exists())).hexdigest()[:12]
    fait = json.loads(memoire.read_text(encoding="utf-8")) if memoire.exists() else {}
    t0 = time.time()
    vider()
    cr = module_cremaillere()
    ob = objets_complets("SM_voie_cremaillere", cr)
    exporter([ob], voie / "fbx" / "SM_voie_cremaillere.fbx")
    for n, ident in enumerate(ids, 1):
        donnees = hashlib.sha1((voie / "blocs" / ident / "voie.npz").read_bytes()).hexdigest()[:12]
        cle = "%s-%s" % (donnees, dessin)
        court = ident.replace("-", "m")
        if not o.refaire and fait.get(ident, {}).get("empreinte") == cle and all((voie / "fbx" / f).exists() for f in fait[ident]["fichiers"]):
            continue
        vider()
        meta, tab = lire_bloc(voie, ident)
        M, Mc, gares = bloc_maillage(meta, tab)
        res = {"empreinte": cle, "fichiers": [], "triangles": 0, "crem": np.round(tab.get("crem", np.zeros((0, 5))), 4).tolist(),
               "triangles_collision": Mc.triangles(), "gares": {}}
        if M.triangles():
            ob = objets_complets("SM_voie_" + court, M)
            res["triangles"] = sum(len(p.vertices) - 2 for p in ob.data.polygons)
            exporter([ob], voie / "fbx" / ("SM_voie_%s.fbx" % court))
            res["fichiers"].append("SM_voie_%s.fbx" % court)
        if Mc.triangles():
            oc = objet_blender("SM_voiecol_" + court, Mc)
            exporter([oc], voie / "fbx" / ("SM_voiecol_%s.fbx" % court))
            res["fichiers"].append("SM_voiecol_%s.fbx" % court)
        for nom, (Mg, Mgc) in gares.items():
            og = objets_complets("SM_gare_" + nom_fichier(nom), Mg)
            ogc = objet_blender("SM_garecol_" + nom_fichier(nom), Mgc)
            res["gares"][nom] = sum(len(p.vertices) - 2 for p in og.data.polygons)
            exporter([og], voie / "fbx" / ("SM_gare_%s.fbx" % nom_fichier(nom)))
            exporter([ogc], voie / "fbx" / ("SM_garecol_%s.fbx" % nom_fichier(nom)))
            res["fichiers"] += ["SM_gare_%s.fbx" % nom_fichier(nom), "SM_garecol_%s.fbx" % nom_fichier(nom)]
        fait[ident] = res
        print("bloc %s : %d triangles%s (%d sur %d, %.0f s)" % (ident, res["triangles"], "".join(", gare %s %d" % kv for kv in res["gares"].items()),
                                                                n, len(ids), time.time() - t0), flush=True)
        memoire.write_text(json.dumps(fait, sort_keys=True), encoding="utf-8")


if __name__ == "__main__":
    main()
