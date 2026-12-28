"""Plantes du désert (Blender), communes aux zones sèches : genévriers torses (vivants et morts), arbre de Josué, yuccas,
figuiers de Barbarie, armoise, éphédra, herbe grama, virevoltant, fleurs, bois blanchi, crâne de bovin.
Conventions de foret.py ; tailles dans monde/commun/nature_modeles.json ; couleurs par sommet linéaires (teintes de l'ambiance
de zone données en sRGB). Les versions lointaines reprennent le même squelette : même silhouette, mêmes teintes.

Chargé par modeles.py, qui ajoute FABRIQUES à ses fabriques.
"""
import math

import numpy as np

from foret import mel, surface
from modeles import M, courbe

TAU = 2 * math.pi
HAUT = np.array((0.0, 0.0, 1.0))


def srgb(h):
    """#RRGGBB (sRGB) en couleur linéaire."""
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def unit(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)


def gen(rng):
    return np.random.default_rng(rng.integers(1 << 31))


def lot(x, V, faces, C, mat=0):
    """n petites pièces identiques d'un coup : V (n, k, 3), faces en indices locaux, C diffusable vers V."""
    V = np.asarray(V, float)
    n, k = V.shape[:2]
    if not n:
        return
    C = np.broadcast_to(np.asarray(C, float), V.shape)
    base = x.n
    x.v.append(V.reshape(-1, 3))
    x.c.append(C.reshape(-1, 3).copy())
    x.f.extend([[base + i * k + j for j in f] for i in range(n) for f in faces])
    x.m.extend([mat] * (n * len(faces)))
    x.uv.extend([(0.0, 0.0)] * (n * sum(len(f) for f in faces)))
    x.n += n * k


def repere(d, roulis):
    d = unit(d)
    u = np.cross(d, HAUT if abs(d[2]) < 0.95 else (1.0, 0, 0))
    u = unit(u)
    v = np.cross(d, u)
    return np.column_stack([d, u * math.cos(roulis) + v * math.sin(roulis), v * math.cos(roulis) - u * math.sin(roulis)])


def fin(P, pas):
    """Courbe lisse (Catmull-Rom) passant par P, un point tous les « pas » mètres environ."""
    P = np.asarray(P, float)
    Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = Q[i:i + 4]
        m = max(1, int(round(np.linalg.norm(p2 - p1) / pas)))
        t = (np.arange(m) / m)[:, None]
        out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    out.append(P[-1:])
    return np.concatenate(out)


def reperes(P):
    """Repères transportés le long de la courbe : (tangentes, u, w)."""
    T = unit(np.gradient(P, axis=0))
    h = np.array((1.0, 0, 0)) if abs(T[0][0]) < 0.8 else np.array((0, 1.0, 0))
    U = []
    for t in T:
        h = unit(h - t * (h @ t))
        U.append(h)
    U = np.array(U)
    return T, U, np.cross(T, U)


def point(P, t):
    """Point de la ligne brisée P à la fraction t, et sa direction."""
    i = min(int(t * (len(P) - 1)), len(P) - 2)
    f = t * (len(P) - 1) - i
    return P[i] + (P[i + 1] - P[i]) * f, unit(P[i + 1] - P[i])


def fut_torse(x, P, r, cotes, rng, c_haut, c_bas, mat, pas=0.06, cannel=5, prof=0.25, vrille=2.4, mort=None, evase=0.0,
              noeuds=0.12, tuile=(0.5, 0.9), lobes=0.0, patine=0.0, bouts=None):
    """Bois torse : cannelures en spirale, crêtes fibreuses, nœuds ; mort = (angle, demi-largeur, couleur) : bande à nu.
    r : rayons de la base au bout."""
    P = fin(P, pas)
    n = len(P)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    R = np.interp(s / s[-1], np.linspace(0, 1, len(r)), r)
    _, U, W = reperes(P)
    a = np.linspace(0, TAU, cotes, endpoint=False)
    A, S = np.meshgrid(a, s)
    f = rng.uniform(0, TAU, 8)
    ph = A + vrille * S + 0.35 * np.sin(S * 3.1 + f[0]) + 0.2 * np.sin(S * 7.3 + 2 * A + f[1])
    g = np.abs(np.sin(0.5 * cannel * ph + 0.9 * np.sin(2.3 * S + f[2]) * np.sin(A + f[3])))
    creux = np.clip(1 - g * 2.0, 0, 1)
    g2 = np.abs(np.sin(1.5 * cannel * ph + 1.4 * np.sin(5.0 * S + 3 * A + f[4])))
    fente = np.clip(1 - g2 * 3.0, 0, 1) * np.clip(np.sin(S * 4.3 + 2 * A + f[5]) + 0.6, 0, 1)
    bosse = np.sin(2 * A + S * 5.0 + f[6]) * np.sin(3 * A - S * 8.7 + f[7])
    Rg = R[:, None] * (1 + prof * (g ** 0.5 - 0.65) - prof * 0.45 * fente + noeuds * bosse)
    if lobes:                                                       # section irrégulière : ni ronde ni régulière
        Rg = Rg * (1 + lobes * (np.sin(2 * (A + 0.6 * vrille * S) + f[4]) * 0.6 + np.sin(3 * (A + vrille * S) - 1.9 * S + f[5]) * 0.4))
    Rg = Rg * (1 + evase * np.exp(-np.maximum(P[:, 2], 0)[:, None] / 0.22) * (0.55 + 0.9 * np.abs(np.sin(2.5 * A + f[2]))))
    fil = np.sin(cannel * 3.7 * ph + 3 * np.sin(S * 1.7 + f[3])) * 0.5 + 0.5
    ton = 0.82 + 0.36 * fil + 0.16 * np.sin(cannel * 0.5 * ph + f[4])
    C = mel(np.zeros(A.shape + (3,)) + c_haut, np.asarray(c_bas), np.maximum(creux, fente * 0.8)) * ton[..., None]
    if patine:                                                      # gerçures fines et plaques sombres, rousses ou argentées
        gerce = np.clip(1 - np.abs(np.sin(cannel * 1.9 * ph + 2.6 * np.sin(S * 2.9 + f[6]))) * 4.5, 0, 1) * np.clip(np.sin(S * 6.1 + 2 * A + f[7]) + 0.5, 0, 1)
        pl = np.sin(S * 3.3 + A + f[2]) * np.sin(S * 1.9 - 2 * A + f[3])
        C = mel(C, C * np.array((0.55, 0.42, 0.33)), np.clip(pl * 2.4 - 0.5, 0, 1) * patine)
        C = mel(C, C * 1.4, np.clip(-pl * 2.0 - 0.5, 0, 1) * patine)
        C = mel(C, C * 0.22, gerce * patine)
        Rg = Rg * (1 - 0.10 * gerce * patine)
    if mort is not None:
        a0, larg, cm = mort
        da = (ph - a0 + math.pi) % TAU - math.pi
        m = np.clip((larg - np.abs(da)) * 4 + 0.5 * np.sin(S * 9 + 3 * A), 0, 1)
        cb = np.asarray(cm) * (0.72 + 0.56 * fil[..., None])
        cb = mel(cb, np.asarray(cm) * 0.28, np.maximum(creux, fente))
        C = mel(C, cb, m)
        Rg = Rg * (1 - 0.07 * m)
    V = P[:, None, :] + Rg[..., None] * (np.cos(A)[..., None] * U[:, None, :] + np.sin(A)[..., None] * W[:, None, :])
    V[..., 2] = np.maximum(V[..., 2], -0.22)
    surface(x, V, np.clip(C, 0, 1), mat, tuile)
    if bouts is not None:                                           # les deux anneaux d'extrémité, pour fermer le tube
        bouts.extend([V[0].copy(), V[-1].copy()])
    return P, R


def torons(x, P, r, n, rng, c_haut, c_bas, mat, vrille=3.0, pas=0.08, cotes=7, gros=0.45):
    """Bois mort torse : des côtes vrillées, veinées et fendues, à demi prises dans le coeur ; les crevasses sont vraies."""
    Pf = fin(P, pas)
    lg = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Pf, axis=0), axis=1))])
    R = np.interp(lg / lg[-1], np.linspace(0, 1, len(r)), r)
    _, U, W = reperes(Pf)
    for j in range(n):
        a = j * TAU / n + rng.uniform(-0.35, 0.35) + vrille * lg + 0.35 * np.sin(lg * rng.uniform(3, 7) + rng.uniform(0, TAU))
        i0 = int(rng.integers(0, max(1, len(Pf) // 5))) if j % 2 else 0
        i1 = len(Pf) - (int(rng.integers(0, max(1, len(Pf) // 3))) if j % 3 else 0)
        if i1 - i0 < 4:
            continue
        ec = R * rng.uniform(0.74, 0.94)
        Q = Pf + (U * np.cos(a)[:, None] + W * np.sin(a)[:, None]) * ec[:, None]
        Q[:, 2] = np.maximum(Q[:, 2], -0.15)
        ii = np.unique(np.linspace(i0, i1 - 1, 6).astype(int))
        m = float(R[i0:i1].mean()) * gros * rng.uniform(0.65, 1.15)
        rr = [m * 0.3] + [float(R[i]) * gros * rng.uniform(0.7, 1.15) for i in ii[1:-1]] + [0.003]
        c = c_haut * rng.uniform(0.78, 1.18)
        fut_torse(x, Q[ii], rr, cotes, np.random.default_rng(int(rng.integers(1 << 31))), c, c_bas, mat, pas=pas, cannel=3, prof=0.42,
                  vrille=vrille * 1.6, noeuds=0.2, lobes=0.25, patine=1.0)


def brindille(x, P, r0, r1, c, mat, cotes=3):
    x.tube(P, np.linspace(r0, r1, len(P)), cotes, c, mat)


def diamant(x, o, d, n, L, w, c, mat=0, ventre=0.55):
    """Petite feuille en losange (2 triangles)."""
    d = unit(d)
    t = unit(np.cross(d, n))
    x.ajoute([o, o + d * L * ventre + t * w, o + d * L, o + d * L * ventre - t * w], [(0, 1, 2), (0, 2, 3)], c, mat)


# ------------------------------------------------------------------ genévrier
def _brin_genevrier(rng):
    """Un plumeau d'écailles : un axe et trois ramules couverts de brins courts et fins (un triangle chacun). Axe x, 10 cm."""
    V, S, F = [], [], []

    def brin(b, d, L, w, s0, s1):
        d = unit(d)
        t = unit(np.cross(d, rng.normal(0, 1, 3))) * w
        n = len(V)
        V.extend([b - t, b + t, b + d * L])
        S.extend([s0, s0, s1])
        F.append((n, n + 1, n + 2))

    axes = [(np.zeros(3), unit((1.0, 0, 0.05)), 0.098)]
    for j in range(3):
        an, th = j * 2.3 + rng.uniform(-0.4, 0.4), rng.uniform(0.6, 0.95)
        d = np.array((math.cos(th), math.sin(th) * math.cos(an), math.sin(th) * math.sin(an)))
        axes.append((axes[0][1] * 0.098 * (0.12 + 0.24 * j), d, rng.uniform(0.050, 0.066)))
    for b, d, lg in axes:
        brin(b, d, lg * 1.12, 0.0030, 0.6, 1.2)
        n = int(round(lg / 0.0076))
        u = unit(np.cross(d, (0.2, 0.3, 1.0)))
        v = np.cross(d, u)
        for k in range(n):
            t = (k + 0.5) / n
            an, th = k * 2.4 + rng.uniform(-0.5, 0.5), rng.uniform(0.45, 0.95)
            dd = d * math.cos(th) + (u * math.cos(an) + v * math.sin(an)) * math.sin(th)
            brin(b + d * lg * t, dd, rng.uniform(0.015, 0.027) * (1.12 - 0.42 * t), 0.0033, 0.74, rng.uniform(1.1, 1.45))
    return np.array(V), F, np.array(S)


def _baies(x, centres, rng, mat=2):
    """Baies bleu gris pruineuses : octaèdres en grappes."""
    if not len(centres):
        return
    O = np.array([(1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)
    F = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)]
    P = np.repeat(np.asarray(centres), 4, 0) + rng.normal(0, 0.013, (4 * len(centres), 3))
    r = rng.uniform(0.0038, 0.0058, (len(P), 1, 1))
    C = srgb("#687C96") * rng.uniform(0.7, 1.2, (len(P), 1, 1))
    lot(x, P[:, None, :] + O[None] * r, F, C, mat)


def genevrier(nom, p, rng, loin=False):
    """Genévrier de l'Utah : plusieurs troncs torses dès la base, écorce en lanières, bois mort blanchi, couronne basse,
    irrégulière et trouée, en touffes d'écailles vert olive, baies bleu gris."""
    x = M()
    rs, rd = gen(rng), gen(rng)
    H, Rc, mort = p["h"], p["rayon"], p.get("mort", 0.2)
    k = H / 4.2
    ecorce_h, ecorce_b = np.array((0.80, 0.76, 1.0)), np.array((0.18, 0.16, 0.20))       # multiplie la photo d'écorce (gris brun)
    blanc = srgb("#B4A690")
    # les troncs
    tiges = []
    nt = 4 if H > 3 else 3
    a0 = rs.uniform(0, TAU)
    for i in range(nt):
        a = a0 + i * TAU / nt + rs.uniform(-0.45, 0.45)
        ca, sa = math.cos(a), math.sin(a)
        pench = 0.2 if i == 0 else rs.uniform(0.55, 0.95)
        L = H * (0.78 if i == 0 else rs.uniform(0.44, 0.66))
        P = courbe((0.12 * k * ca, 0.12 * k * sa, -0.16), (ca * pench, sa * pench, 1.0), L, 6, rs, 0.03, 0.21)
        r0 = k * (0.175 if i == 0 else rs.uniform(0.095, 0.135))
        tiges.append((P, r0))
    # les touffes : des centres dans un ovoïde bosselé, avec une trouée
    centre = np.array((0.0, 0.0, H * 0.58))
    rayons = np.array((Rc, Rc, H * 0.40))
    n_t = int(round(72 * (Rc / 1.9) ** 1.25))
    trou = rs.uniform(0, TAU)
    ph1, ph2 = rs.uniform(0, TAU, 2)
    touffes = []
    for essai in range(2500):
        if len(touffes) >= n_t:
            break
        v = unit(rs.normal(0, 1, 3))
        rf = rs.uniform(0.25, 1.0) ** 0.55
        az = math.atan2(v[1], v[0])
        bos = 1 + 0.22 * math.sin(2 * az + ph1) + 0.14 * math.sin(5 * az + 3 * v[2] + ph2)
        c = centre + v * rayons * rf * (bos, bos, 1.0)
        rt = max(0.17, k ** 0.6 * rs.uniform(0.21, 0.33)) * (1.15 - 0.2 * rf)
        if c[2] < 0.22 * k + rt * 0.6 or c[2] > H - rt * 0.9:
            continue
        if abs((az - trou + math.pi) % TAU - math.pi) < 0.36 and 0.3 * H < c[2] < 0.72 * H and rf > 0.55:
            continue
        if any(np.linalg.norm(c - c2) < 0.68 * (rt + r2) for c2, r2 in touffes):
            continue
        touffes.append((c, rt))
    touffes.append((np.array((tiges[0][0][-1][0], tiges[0][0][-1][1], H - 0.24 * k)), 0.2 * k ** 0.6))
    # bois : troncs
    mort_trait = (rs.uniform(0, TAU), math.pi * mort * 0.95, blanc)
    squelette = []                                                  # (point, rayon) où les branches peuvent naître
    for i, (P, r0) in enumerate(tiges):
        rr = [r0 * 1.12, r0 * 0.86, r0 * 0.68, r0 * 0.5, r0 * 0.3, r0 * 0.14]
        m = mort_trait if i < 2 else None
        fut_torse(x, P, rr, 9 if loin else (26 if i == 0 else 18), np.random.default_rng(int(rs.integers(1 << 31))), ecorce_h, ecorce_b, 0,
                  pas=0.4 if loin else 0.07, cannel=5 if i == 0 else 4, prof=0.38, vrille=2.6, mort=m, evase=0.45, noeuds=0.14)
        for t in np.linspace(0.12, 1.0, 14):
            squelette.append((point(P, t)[0], float(np.interp(t, np.linspace(0, 1, 6), rr))))
    # branches vers chaque touffe
    for c, rt in sorted(touffes, key=lambda t_: math.hypot(t_[0][0], t_[0][1])):
        d = [np.linalg.norm(q - c) + 1.3 * max(0.0, q[2] - c[2] + 0.12) + (0.35 if rq < 0.02 else 0) for q, rq in squelette]
        q, rq = squelette[int(np.argmin(d))]
        lg = np.linalg.norm(c - q)
        t = np.linspace(0, 1, 5)[:, None]
        B = q + (c - q) * t
        B[1:-1] += rs.normal(0, 0.042 * lg + 0.01, (3, 3))
        B[:, 2] -= 0.14 * lg * np.sin(math.pi * t[:, 0])
        rb = min(rq * 0.8, 0.024 + 0.042 * lg)
        rb = max(rb, 0.018)
        if not loin:
            fut_torse(x, B, [rb, rb * 0.75, rb * 0.55, 0.011], 6, np.random.default_rng(int(rs.integers(1 << 31))), ecorce_h, ecorce_b, 0,
                      pas=0.09, cannel=3, prof=0.3, vrille=3.0, noeuds=0.1)
        else:
            rs.integers(1 << 31)
            if lg > 0.3:
                brindille(x, B[::2], rb, 0.012, ecorce_h, 0)
        for j in (1, 2, 3, 4):
            squelette.append((B[j], rb * (1 - 0.18 * j)))
    # le feuillage : des rameaux courts autour de chaque centre, les brins d'écailles au bout
    gabarits = [_brin_genevrier(rd) for _ in range(10)]
    sombre, moyen, clair = srgb("#4A5142"), srgb("#5D644C"), srgb("#7F8264")
    loin_V, loin_C, baies = [], [], []
    for c, rt in touffes:
        ton = rs.uniform(0, 1)
        base = mel(sombre, moyen, ton * 1.6) if ton < 0.65 else mel(moyen, clair, (ton - 0.65) * 2.6)
        n_r = max(3, int(round((5.4 if H > 3 else 6.0) * (rt / 0.25) ** 1.5)))
        baie_ici = rs.random() < 0.45
        for j in range(n_r):
            v = unit(rs.normal(0, 1, 3) + (0, 0, 0.45))
            e = c + v * rt * rs.uniform(0.45, 0.82) * np.array((1.0, 1.0, 1.2))
            mi = (c + e) / 2 + rs.normal(0, 0.035, 3)
            haut = 0.82 + 0.34 * np.clip((e[2] - c[2]) / rt * 0.5 + 0.5, 0, 1)
            if not loin:
                brindille(x, [c, mi, e], 0.009, 0.0025, np.array((0.55, 0.48, 0.45)), 0)
                for m in range(5):
                    t = rd.uniform(0.3, 1.02)
                    o = c + (mi - c) * min(t, 0.5) * 2 + (e - mi) * max(t - 0.5, 0) * 2 + rd.normal(0, 0.016, 3)
                    d = unit(e - c) * 0.7 + rd.normal(0, 0.55, 3) + (0, 0, 0.65)
                    GV, GF, GS = gabarits[rd.integers(10)]
                    ech = rd.uniform(1.0, 1.4)
                    V = GV * ech @ repere(d, rd.uniform(0, TAU)).T + o
                    col = base * haut * rd.uniform(0.82, 1.18)
                    lot(x, V[None], GF, (GS[:, None] * col)[None], 1)
                if baie_ici and rs.random() < 0.4:
                    baies.append(c + (e - c) * 0.93 + rd.normal(0, 0.025, 3))
            else:
                for m in range(7):
                    o = c + (e - c) * rd.uniform(0.3, 1.35) + rd.normal(0, 0.03, 3)
                    d = unit(rd.normal(0, 1, 3) + (0, 0, 0.7))
                    t_ = unit(np.cross(d, rd.normal(0, 1, 3)))
                    L = rd.uniform(0.11, 0.17)
                    loin_V.append([o - d * L * 0.4, o + t_ * L * 0.15, o + d * L * 0.6, o - t_ * L * 0.15])
                    loin_C.append(base * haut * rd.uniform(0.85, 1.2))
        # le cœur de la touffe : deux plumeaux sombres au milieu, pour qu'on voie moins au travers
        if not loin:
            for q_ in range(2):
                GV, GF, GS = gabarits[rd.integers(10)]
                d = unit(rd.normal(0, 1, 3) + (0, 0, 0.3))
                V = GV * rd.uniform(1.25, 1.55) @ repere(d, rd.uniform(0, TAU)).T + c - d * 0.07
                lot(x, V[None], GF, (GS[:, None] * base * rd.uniform(0.5, 0.75))[None], 1)
            continue
        n_c = 12
        o = c + unit(rd.normal(0, 1, (n_c, 3))) * rt * rd.uniform(0.1, 0.55, (n_c, 1))
        d = unit(rd.normal(0, 1, (n_c, 3)) + (0, 0, 0.5))
        t_ = unit(np.cross(d, rd.normal(0, 1, (n_c, 3))))
        L = rt * 0.75
        V = np.stack([o - d * L * 0.5, o + t_ * L * 0.22, o + d * L * 0.5, o - t_ * L * 0.22], 1)
        lot(x, V, [(0, 1, 2, 3)], base * 0.62, 1)
    if loin:
        lot(x, np.array(loin_V), [(0, 1, 2, 3)], np.array(loin_C)[:, None, :], 1)
    else:
        _baies(x, baies, rd)
    # branches mortes blanchies qui percent la couronne
    for i in range(int(round(2 + mort * 13))):
        P, r0 = tiges[int(rs.integers(len(tiges)))]
        o = point(P, rs.uniform(0.3, 0.98))[0]
        an = math.atan2(o[1], o[0]) + rs.normal(0, 0.7)
        d = (math.cos(an), math.sin(an), rs.uniform(0.05, 1.1))
        lg = rs.uniform(0.55, 1.0) * Rc * 0.85
        B = courbe(o, d, lg, 5, rs, 0.05, 0.3)
        B[:, 2] = np.clip(B[:, 2], 0.08, H * 0.97)
        rb = r0 * rs.uniform(0.2, 0.36)
        g = np.random.default_rng(int(rs.integers(1 << 31)))
        cm = blanc * rs.uniform(0.8, 1.15)
        fut_torse(x, B, [rb, rb * 0.7, rb * 0.45, 0.005], 5 if loin else 12, g, cm, cm * 0.3, 2, pas=0.3 if loin else 0.065, cannel=3,
                  prof=0.45, vrille=4.0, lobes=0.18, patine=0.9)
        for j in range(int(rs.integers(2, 5))):
            o2, e2 = point(B, rs.uniform(0.3, 0.9))
            Q = courbe(o2, e2 + rs.normal(0, 0.9, 3), rs.uniform(0.1, 0.4) * k, 3, rs, 0.03, 0.35)
            if not loin:
                brindille(x, Q, rb * 0.3, 0.002, cm, 2, 4)
    # lanières d'écorce qui se décollent, en spirale autour des troncs
    if not loin:
        for i, (P, r0) in enumerate(tiges):
            rr = [r0 * 1.12, r0 * 0.86, r0 * 0.68, r0 * 0.5, r0 * 0.3, r0 * 0.14]
            Pf = fin(P, 0.07)
            _, U, W = reperes(Pf)
            n = len(Pf)
            for j in range(120 if i == 0 else 60):
                i0 = int(rd.integers(0, int(n * 0.75)))
                lg = int(rd.integers(3, 7))
                a = rd.uniform(0, TAU)
                large = rd.uniform(0.004, 0.012)
                decolle = rd.uniform(0.0, 0.035) * (rd.random() < 0.35)
                V = []
                for q in range(5):
                    ii = min(n - 1, i0 + int(round(lg * q / 4)))
                    ang = a - 2.6 * (ii - i0) * 0.07
                    r = float(np.interp(ii / (n - 1), np.linspace(0, 1, 6), rr)) * (1.17 + 0.45 * math.exp(-max(Pf[ii][2], 0) / 0.22)) + 0.004
                    r += decolle * (abs(q - 1) / 3) ** 2
                    if Pf[ii][2] < -0.08:
                        r *= 0.6
                    rad = U[ii] * math.cos(ang) + W[ii] * math.sin(ang)
                    lat = -U[ii] * math.sin(ang) + W[ii] * math.cos(ang)
                    w = large * (1 - 0.8 * abs(q / 4 - 0.45) * 1.6)
                    c_ = Pf[ii] + rad * r
                    c_[2] = max(c_[2], -0.14)
                    V += [c_ - lat * max(w, 0.001), c_ + lat * max(w, 0.001)]
                col = mel(srgb("#8E7A60"), srgb("#A49A8C"), rd.random()) * rd.uniform(0.35, 0.9)
                x.ajoute(V, [(2 * q, 2 * q + 1, 2 * q + 3, 2 * q + 2) for q in range(4)], col, 2)
    return x


def genevrier_mort(nom, p, rng, loin=False):
    """Genévrier mort sculpté par le vent : tronc spiralé gris argenté, grosses racines, branches cassées effilées."""
    x = M()
    H, Rc = p["h"], p["rayon"]
    gris = srgb("#9C9080")
    g = lambda: np.random.default_rng(int(rng.integers(1 << 31)))
    k = H / 3.4
    a0 = rng.uniform(0, TAU)
    # trois membres tordus ensemble depuis la base
    membres = []
    for i, (lg, r0, pench) in enumerate(((1.04, 0.19, 0.22), (0.72, 0.13, 0.85), (0.50, 0.10, 1.5))):
        a = a0 + i * 2.2 + rng.uniform(-0.4, 0.4)
        ca, sa = math.cos(a), math.sin(a)
        P = [np.array((0.07 * ca, 0.07 * sa, -0.17))]
        d = unit((ca * pench * 0.6, sa * pench * 0.6, 1.0))
        for j in range(7):
            d = unit(d + rng.normal(0, 0.30, 3) + (ca * pench * 0.08 + 0.22 * math.cos(a + j * 1.3), sa * pench * 0.08 + 0.22 * math.sin(a + j * 1.3), 0.12))
            P.append(P[-1] + d * H * lg / 7)
        P = np.array(P)
        P[:, 2] = np.where(P[:, 2] > 0, P[:, 2] * H * min(lg, 0.99) / max(P[:, 2].max(), 0.1), P[:, 2])
        rr = [r0 * k * 1.15, r0 * k * 0.95, r0 * k * 0.72, r0 * k * 0.55, r0 * k * 0.36, 0.012]
        membres.append((P, r0 * k, rr))
        fut_torse(x, P, [q_ * 0.78 for q_ in rr[:-1]] + [rr[-1]], 34 if i == 0 else 22, g(), gris * 0.9, gris * 0.17, 0, pas=0.065,
                  cannel=(5, 3, 3)[i], prof=0.45, vrille=(2.3, -1.4, 3.0)[i], evase=0.6, noeuds=0.2, lobes=0.3, patine=1.0)
        torons(x, P, rr, (7, 5, 4)[i], rng, gris * 1.02, gris * 0.22, 0, vrille=(2.3, -1.4, 3.0)[i], pas=0.085, cotes=8, gros=0.40)
    # branches cassées, coudées, effilées
    for i in range(17):
        P, r0, rr = membres[int(rng.choice(3, p=(0.55, 0.3, 0.15)))]
        t = rng.uniform(0.28, 0.92)
        o = point(P, t)[0]
        an = rng.uniform(0, TAU)
        d = (math.cos(an), math.sin(an), rng.uniform(-0.15, 0.9))
        lg = rng.uniform(0.25, 1.0) * Rc * (1.15 - 0.5 * t)
        B = courbe(o, d, lg, 5, rng, 0.06, 0.34)
        B[:, 2] = np.maximum(B[:, 2], 0.06)
        rb = float(np.interp(t, np.linspace(0, 1, 6), rr)) * rng.uniform(0.35, 0.6)
        casse = rng.random() < 0.35
        c = gris * rng.uniform(0.85, 1.18)
        fut_torse(x, B, [rb, rb * 0.72, rb * 0.5, rb * (0.42 if casse else 0.06)], 11, g(), c, c * 0.28, 0, pas=0.065, cannel=3, prof=0.45,
                  vrille=4.5, lobes=0.2, patine=0.9)
        if casse:                                                   # bout éclaté
            e = unit(B[-1] - B[-2])
            R_ = repere(e, 0)
            for j in range(6):
                an = j * TAU / 6
                b = B[-1] + (R_[:, 1] * math.cos(an) + R_[:, 2] * math.sin(an)) * rb * 0.35
                pt = b + e * rng.uniform(0.02, 0.11) + rng.normal(0, 0.008, 3)
                t1, t2 = R_[:, 1] * rb * 0.18, R_[:, 2] * rb * 0.18
                x.ajoute([b + t1, b + t2, b - t1, b - t2, pt], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], c * rng.uniform(0.7, 1.2), 0)
        for j in range(int(rng.integers(1, 5))):
            o2, e2 = point(B, rng.uniform(0.25, 0.95))
            Q = courbe(o2, e2 * 0.6 + rng.normal(0, 0.8, 3), rng.uniform(0.08, 0.45) * k, 3, rng, 0.04, 0.35)
            Q[:, 2] = np.maximum(Q[:, 2], 0.03)
            brindille(x, Q, rb * 0.32, 0.0015, c * 0.9, 0, 5)
    # racines affleurantes
    for i in range(7):
        an = i * TAU / 7 + rng.uniform(-0.35, 0.35)
        d = np.array((math.cos(an), math.sin(an), 0.0))
        t = np.array((-d[1], d[0], 0.0))
        lg = rng.uniform(0.45, 1.0) * k
        Q = [d * (0.07 + lg * q) + t * math.sin(q * 5 + an) * 0.1 * q + (0, 0, 0.3 * (1 - q) ** 2 - 0.13 * q - 0.02) for q in np.linspace(0, 1, 6)]
        fut_torse(x, Q, [0.11 * k, 0.07 * k, 0.04 * k, 0.012], 12, g(), gris * 0.8, gris * 0.25, 0, pas=0.07, cannel=3, prof=0.4, vrille=3.0,
                  lobes=0.2, patine=1.0)
    return x


# ------------------------------------------------------------------ feuilles raides (yuccas)
def raides(x, o, d, L, w, rng, c_base, c_haut, c_pointe, mat=0, courbe_=0.06, fold=0.55, loin=False):
    """n feuilles raides en gouttière, à pointe piquante. o, d : (n, 3) ; L, w : (n,)."""
    n = len(o)
    d = unit(d)
    s = np.cross(d, HAUT)
    s = np.where(np.linalg.norm(s, axis=1, keepdims=True) < 0.05, np.array((1.0, 0, 0)), s)
    s = unit(s)
    nz = np.cross(s, d)                                             # « dessus » de la feuille
    a = rng.uniform(-0.45, 0.45, n)[:, None]
    s, nz = s * np.cos(a) + nz * np.sin(a), nz * np.cos(a) - s * np.sin(a)
    L, w = np.asarray(L)[:, None], np.asarray(w)[:, None]
    cb, ch, cp = (np.broadcast_to(c, (n, 3)) for c in (c_base, c_haut, c_pointe))
    if loin:
        V = np.stack([o - s * w, o + s * w, o + d * L + HAUT * L * courbe_], 1)
        lot(x, V, [(0, 1, 2)], np.stack([cb, (cb + ch) / 2, ch], 1), mat)
        return
    V, C = [], []
    for q, lq, cq in ((0.0, 0.75, cb), (0.45, 1.0, (cb + 2 * ch) / 3), (0.86, 0.42, ch)):
        m = o + d * L * q + HAUT * L * courbe_ * q * q
        V += [m - s * w * lq + nz * w * lq * fold, m, m + s * w * lq + nz * w * lq * fold]
        C += [cq * 1.08, cq * 0.82, cq * 1.08]
    V.append(o + d * L + HAUT * L * courbe_)
    C.append(cp)
    lot(x, np.stack(V, 1), [(0, 1, 4, 3), (1, 2, 5, 4), (3, 4, 7, 6), (4, 5, 8, 7), (6, 7, 9), (7, 8, 9)], np.stack(C, 1), mat)


def spheriques(rng, n, z_min, z_max):
    """n directions régulièrement réparties entre deux hauteurs (spirale dorée)."""
    z = z_min + (z_max - z_min) * (np.arange(n) + rng.uniform(0.1, 0.9, n)) / n
    a = np.arange(n) * 2.39996 + rng.uniform(-0.25, 0.25, n)
    r = np.sqrt(np.clip(1 - z * z, 0, 1))
    return np.stack([r * np.cos(a), r * np.sin(a), z], 1), z


# ------------------------------------------------------------------ arbre de Josué
def josue(nom, p, rng, loin=False):
    """Yucca brevifolia : tronc fibreux, bras fourchus et coudés, rosettes de dagues au bout, vieilles feuilles sèches
    rabattues sous les rosettes."""
    x = M()
    rs, rd = gen(rng), gen(rng)
    H, Rc = p["h"], p["rayon"]
    bras, bouts = [], []                                            # (points, r0, r1, niveau, terminal)

    def pousse(o, az, el, L, r, niv):
        d = np.array((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
        P = [o]
        for j in range(4):
            d = unit(d + rs.normal(0, 0.11, 3) + (0, 0, (0.02, 0.09, 0.19, 0.28)[niv]))      # le coude : part, puis se redresse
            P.append(P[-1] + d * L / 4)
        P = np.array(P)
        fourche = niv == 0 or (niv == 1 and rs.random() < 0.9) or (niv == 2 and rs.random() < 0.5)
        bras.append((P, r, r * 0.82, niv, not fourche))
        if not fourche:
            bouts.append((P[-1], unit(P[-1] - P[-2])))
            return
        nf = 3 if niv == 0 else 2
        a1 = rs.uniform(0, TAU) if niv == 0 else az - math.pi / 2 + rs.uniform(-0.5, 0.5)
        for f in range(nf):
            a2 = a1 + f * TAU / nf + rs.uniform(-0.35, 0.35)
            pousse(P[-1] - d * r * 0.4, a2, rs.uniform(-0.15, 0.40), (1.45, 0.85, 0.55)[niv] * rs.uniform(0.75, 1.25), r * 0.78, niv + 1)

    pousse(np.array((0.0, 0.0, -0.2)), rs.uniform(0, TAU), 1.52, H * 0.36, 0.22, 0)
    # mise à la taille de la fiche
    tous = np.array([b for b, _ in bouts])
    fz = (H - 0.36) / tous[:, 2].max()
    fr = (Rc - 0.30) / max(np.hypot(tous[:, 0], tous[:, 1]).max(), 0.1)
    ech = np.array((min(1.6, max(0.7, fr)), min(1.6, max(0.7, fr)), fz))
    bras = [(np.where(P[:, 2:3] < 0, P, P * ech), a, b, niv, t) for P, a, b, niv, t in bras]
    bouts = [(b * ech, unit(d * ech)) for b, d in bouts]

    fibre_h, fibre_b = srgb("#7A7062"), srgb("#2E2822")
    sec, sec2 = srgb("#9C8E78"), srgb("#66594A")
    for P, r0, r1, niv, terminal in bras:
        rr = [r0 * 1.25, r0, r1] if niv == 0 else [r0 * 1.05, (r0 + r1) / 2, r1]
        g = np.random.default_rng(int(rs.integers(1 << 31)))
        fut_torse(x, P, rr, 7 if loin else 22, g, fibre_h * 0.75, fibre_b * 0.8, 0, pas=0.5 if loin else 0.08, cannel=9, prof=0.14, vrille=0.15,
                  evase=0.18, noeuds=0.025, patine=1.0)
        Pf = fin(P, 0.05)
        _, U, W = reperes(Pf)
        lg = np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
        # les bases des anciennes feuilles : des écailles imbriquées comme des tuiles, pointe en bas
        n = int(lg * (40 if loin else 700 if niv == 0 else 420))
        t = rd.uniform(0.02 if niv == 0 else 0, 1.0, n)
        ii = (t * (len(Pf) - 1)).astype(int)
        an = rd.uniform(0, TAU, n)
        rad = U[ii] * np.cos(an)[:, None] + W[ii] * np.sin(an)[:, None]
        rl = (r0 + (r1 - r0) * t)[:, None]
        T = unit(np.gradient(Pf, axis=0))[ii]
        if niv == 0:
            rl = (np.interp(t, np.linspace(0, 1, len(rr)), rr) * (1.02 + 0.2 * np.exp(-np.maximum(Pf[ii][:, 2], 0) / 0.22)))[:, None]
        o = Pf[ii] + rad * rl * 0.99
        lat = np.cross(T, rad)
        w = 0.040 if loin else 0.022
        lg_ = rd.uniform(0.055, 0.12, n)[:, None] * (1.6 if loin else 1.0)
        V = np.stack([o - lat * w, o + lat * w, o - T * lg_ + rad * lg_ * rd.uniform(0.12, 0.4, n)[:, None]], 1)
        garde = o[:, 2] > 0.12
        ce = mel(np.zeros((n, 3)) + fibre_h, sec2, rd.random(n)) * rd.uniform(0.5, 1.35, n)[:, None]
        ce3 = np.stack([ce * 0.55, ce * 0.55, ce * 1.2], 1)            # sombre à l'attache, claire à la pointe
        lot(x, V[garde], [(0, 1, 2)], ce3[garde], 1)
        if niv == 0:                                                  # vieilles feuilles mortes rabattues et serrées sur le tronc
            pied = lambda o_, t_: np.interp(t_, np.linspace(0, 1, len(rr)), rr) * (1.05 + 0.22 * np.exp(-np.maximum(o_, 0) / 0.22))
            n = int(lg * (60 if loin else 1900))
            t = rd.uniform(0.06, 1.0, n)
            ii = (t * (len(Pf) - 1)).astype(int)
            an = rd.uniform(0, TAU, n)
            rad = U[ii] * np.cos(an)[:, None] + W[ii] * np.sin(an)[:, None]
            T = unit(np.gradient(Pf, axis=0))[ii]
            o = Pf[ii] + rad * pied(Pf[ii][:, 2], t)[:, None]
            d = unit(-T + rad * rd.uniform(0.04, 0.26, n)[:, None] + rd.normal(0, 0.10, (n, 3)))
            L = np.minimum(rd.uniform(0.11, 0.24, n), np.maximum(o[:, 2] + 0.02, 0.02) / np.maximum(-d[:, 2], 0.2))
            col = mel(np.zeros((n, 3)) + sec, sec2, rd.random(n)) * rd.uniform(0.55, 1.2, n)[:, None]
            raides(x, o, d, L, np.full(n, 0.028 if loin else 0.0095), rd, col * 0.65, col, col * 0.9, 1, 0.0, loin=True)
        # la jupe de feuilles mortes rabattues sous la rosette
        if niv >= 1:
            t0 = 0.25 if terminal else 0.72
            n = int(lg * (1 - t0) * (110 if loin else 700))
            if terminal:
                t = t0 + (0.97 - t0) * rd.random(n) ** 0.7
            else:
                t = rd.uniform(t0, 1.0, n)
            ii = (t * (len(Pf) - 1)).astype(int)
            an = rd.uniform(0, TAU, n)
            rad = U[ii] * np.cos(an)[:, None] + W[ii] * np.sin(an)[:, None]
            T = unit(np.gradient(Pf, axis=0))[ii]
            o = Pf[ii] + rad * (r0 + (r1 - r0) * t)[:, None]
            d = unit(-T * 1.0 + rad * rd.uniform(0.18, 0.75, n)[:, None] + rd.normal(0, 0.16, (n, 3)) - HAUT * 0.25)
            col = mel(np.zeros((n, 3)) + sec, sec2, rd.random(n)) * rd.uniform(0.7, 1.3, n)[:, None]
            col = mel(col, srgb("#C2AE86"), (t > 0.8) * rd.random(n))
            raides(x, o, d, rd.uniform(0.16, 0.30, n), np.full(n, 0.022 if loin else 0.0085), rd, col * 0.8, col, col * 0.7, 1, -0.03,
                   loin=True)
    # les rosettes
    vert, jaune = srgb("#6E7A5C"), srgb("#848C68")
    for o, e in bouts:
        n = 75 if loin else 240
        D, z = spheriques(rd, n, -0.35, 1.0)
        R_ = repere(e, rs.uniform(0, TAU))                           # axe de la rosette : celui du bras
        D = D[:, 2:3] * R_[:, 0] + D[:, 0:1] * R_[:, 1] + D[:, 1:2] * R_[:, 2]
        ton = mel(vert, jaune, rs.random())
        jeune = np.clip((z - 0.55) * 2.2, 0, 1)
        col = mel(np.zeros((n, 3)) + ton, jaune, jeune) * rd.uniform(0.8, 1.2, n)[:, None]
        col = mel(col, sec, np.clip((-z - 0.05) * 3, 0, 1) * 0.7)
        L = rd.uniform(0.28, 0.43, n) * (1 - 0.3 * jeune)
        raides(x, o + D * 0.045 + e * (z[:, None] * 0.07), D, L, np.full(n, 0.036 if loin else 0.0165), rd, col * 0.85, col,
               mel(col, srgb("#7A4A30"), 0.75), 2, 0.02, loin=loin)
    return x


# ------------------------------------------------------------------ yucca
def _cloche(x, o, axe, L, c, rng, mat=1):
    """Fleur de yucca : six tépales charnus en clochette pendante."""
    R_ = repere(axe, rng.uniform(0, TAU))
    a, u, v = R_[:, 0], R_[:, 1], R_[:, 2]
    V, F, C = [o], [], [c * np.array((0.55, 0.72, 0.35))]
    for j in range(6):
        an = j * TAU / 6
        rad = lambda q: u * math.cos(an + q) + v * math.sin(an + q)
        ray = L * (0.44 if j % 2 else 0.38)
        n = len(V)
        V += [o + a * L * 0.55 + rad(-0.55) * ray, o + a * L * 0.55 + rad(0.55) * ray, o + a * L * 0.62 + rad(0) * ray * 1.18,
              o + a * L * (1.0 + 0.06 * (j % 2)) + rad(0) * ray * 0.72]
        C += [c, c, c * 1.04, c * rng.uniform(0.95, 1.1)]
        F += [(0, n, n + 2), (0, n + 2, n + 1), (n, n + 3, n + 2), (n + 2, n + 3, n + 1)]
    x.ajoute(V, F, np.array(C), mat)


def yucca(nom, p, rng, loin=False):
    """Rosette de feuilles raides et piquantes à fils blancs, jupe de feuilles sèches ; hampe de clochettes crème."""
    x = M()
    rs, rd = gen(rng), gen(rng)
    H, hampe, R = p["h"], p["hampe"], p["rayon"]
    bleu = hampe == 0                                               # le second port : plus étroit, plus gris
    vert = srgb("#74825C") if bleu else srgb("#788456")
    n = int(105 if bleu else 118)
    nf = (90 if bleu else 36) if loin else n
    D, z = spheriques(rs, n, -0.04, 1.0)
    L = H * rs.uniform(0.80, 1.08, n) * (1.0 - 0.14 * np.clip(z, 0, 1))
    D = unit(D * (1, 1, 0.95))
    o = np.stack([D[:, 0] * 0.055, D[:, 1] * 0.055, 0.07 + 0.11 * np.clip(z, 0, 1)], 1)
    col = vert * rs.uniform(0.78, 1.22, (n, 1))
    col = mel(col, srgb("#968E62"), np.clip(rs.normal(0, 0.5, n) - 0.35, 0, 1) * (z < 0.45))
    col = mel(col, srgb("#8A9670"), np.clip((z - 0.75) * 4, 0, 1) * 0.6)
    w = np.full(n, 0.0105 if bleu else 0.0165) * rs.uniform(0.85, 1.15, n)
    i = np.linspace(0, n - 1, nf).astype(int)
    arc = rs.uniform(-0.03, 0.13, n)                                # chaque feuille s'arque à sa façon
    for lot_ in range(4):
        j = i[lot_::4]
        raides(x, o[j], D[j], L[j], w[j] * (2.1 if loin else 1.0), rd, mel(col[j], srgb("#D8CFA0"), 0.45), col[j],
               srgb("#5A3522"), 0, float(arc[lot_]), loin=loin)
    # cœur fibreux et jupe de vieilles feuilles sèches, couchées jusqu'au sol
    paille, brun = srgb("#B8A078"), srgb("#74604A")
    brindille(x, [(0, 0, -0.08), (0, 0, 0.05), (0, 0, 0.19)], 0.075, 0.035, brun, 2, 6 if loin else 10)
    m = 24 if loin else 120
    an = rd.uniform(0, TAU, m)
    el = rd.uniform(-0.42, 0.12, m)
    Ds = np.stack([np.cos(an) * np.cos(el), np.sin(an) * np.cos(el), np.sin(el)], 1)
    os_ = np.stack([np.cos(an) * 0.05, np.sin(an) * 0.05, rd.uniform(0.045, 0.11, m)], 1)
    Ls = H * rd.uniform(0.5, 0.85, m)
    # la feuille sèche s'arrête au sol
    bas = os_[:, 2] + Ds[:, 2] * Ls
    Ds[:, 2] = np.where(bas < 0.0, (0.0 - os_[:, 2]) / Ls, Ds[:, 2])
    cs = mel(np.zeros((m, 3)) + paille, brun, rd.random(m)) * rd.uniform(0.75, 1.2, m)[:, None]
    raides(x, os_, Ds, Ls, np.full(m, 0.024 if loin else 0.012), rd, cs * 0.75, cs, cs * 0.8, 2, 0.0, loin=True)
    # fils blancs qui frisent au bord des feuilles
    if not loin:
        blanc = srgb("#E6E0C8")
        for j in range(150):
            q = int(rd.integers(n))
            t = rd.uniform(0.15, 0.7)
            b = o[q] + D[q] * L[q] * t + HAUT * L[q] * 0.07 * t * t
            lat = unit(np.cross(D[q], HAUT) + (1e-6, 0, 0)) * (1 if rd.random() < 0.5 else -1)
            b = b + lat * w[q] + HAUT * w[q] * 0.4
            P = [b]
            d = lat + D[q] * 0.3 - HAUT * 0.4
            for s_ in range(4):
                d = unit(d + rd.normal(0, 0.85, 3))
                P.append(P[-1] + d * 0.014)
            V = []
            for pt in P:
                V += [pt, pt + (0.0011, 0.0004, 0.0009)]
            x.ajoute(V, [(2 * s_, 2 * s_ + 1, 2 * s_ + 3, 2 * s_ + 2) for s_ in range(4)], blanc * rd.uniform(0.8, 1.15), 2)
    if not hampe:
        return x
    tige_c = srgb("#8C8A52")
    pench = rs.normal(0, 0.05, 2)
    S = np.array([(pench[0] * q * q, pench[1] * q * q, 0.1 + (hampe - 0.1) * q) for q in np.linspace(0, 1, 9)])
    x.tube(S, np.linspace(0.027, 0.006, 9), 4 if loin else 8, tige_c, 2)
    for t in (0.16, 0.27, 0.37):                                    # bractées sur la hampe
        for j in range(3):
            an = rs.uniform(0, TAU)
            d = np.array((math.cos(an), math.sin(an), 1.3))
            x.feuille(point(S, t)[0], unit(d), HAUT, 0.11, 0.012, srgb("#C4B48C"), 2, 0.1)
    creme = srgb("#FAF0D0")
    nr = 19
    for k in range(nr):
        q = k / (nr - 1)
        t = 0.52 + 0.45 * q
        b, _ = point(S, t)
        an = k * 2.39996 + rs.uniform(-0.3, 0.3)
        lg = (0.20 - 0.14 * q) * rs.uniform(0.8, 1.15) + 0.02
        d = np.array((math.cos(an), math.sin(an), 0.0))
        P = [b, b + d * lg * 0.55 + (0, 0, lg * 0.55), b + d * lg + (0, 0, lg * 0.78)]
        brindille(x, P, 0.006, 0.0025, tige_c, 2)
        nb = int(rs.integers(5, 9))
        for j in range(nb):
            tj = 0.25 + 0.75 * j / max(1, nb - 1)
            a_, _ = point(np.array(P), tj)
            lat = np.array((-d[1], d[0], 0.0)) * rs.uniform(-0.035, 0.035) + d * rs.uniform(-0.01, 0.03)
            e = a_ + lat + (0, 0, -rs.uniform(0.005, 0.03))
            teinte = creme * rs.uniform(0.88, 1.04)
            if rs.random() < 0.1:
                teinte = teinte * (1.0, 0.82, 0.78)                  # quelques boutons rosés
            if loin:
                if j % 2 == 0:
                    s_ = 0.032
                    x.ajoute([e + (0, 0, s_), e + (s_, 0, -s_ * 0.3), e + (0, s_, -s_ * 0.3), e + (-s_ * 0.7, -s_ * 0.7, -s_ * 0.3), e - (0, 0, s_)],
                             [(0, 1, 2), (0, 2, 3), (0, 3, 1), (4, 2, 1)], teinte, 1)
                continue
            brindille(x, [a_, e], 0.0022, 0.0018, tige_c, 2)
            _cloche(x, e, (lat[0] * 2, lat[1] * 2, -1.0), rs.uniform(0.042, 0.056), teinte, rd)
    for j in range(0 if loin else 9):                              # capsules de l'an passé, brunes, au bas de la grappe
        t = rs.uniform(0.44, 0.56)
        b, _ = point(S, t)
        an = rs.uniform(0, TAU)
        e = b + np.array((math.cos(an) * 0.06, math.sin(an) * 0.06, rs.uniform(0.0, 0.05)))
        brindille(x, [b, e], 0.003, 0.002, srgb("#7A6648"), 2)
        for q_ in range(3):
            x.feuille(e, unit((math.cos(an + q_ * 2.1) * 0.25, math.sin(an + q_ * 2.1) * 0.25, 1.0)),
                      np.array((math.cos(an + q_ * 2.1), math.sin(an + q_ * 2.1), 0.0)), 0.045, 0.011, srgb("#80684A") * rs.uniform(0.7, 1.2), 2, -0.35)
    for j in range(8):                                              # boutons au sommet
        e = S[-1] + rs.normal(0, 0.016, 3) + (0, 0, 0.012 - j * 0.008)
        x.feuille(e, unit(rs.normal(0, 0.35, 3) + (0, 0, 1)), np.array((1.0, 0, 0)), 0.042, 0.012, creme * (0.9, 0.85, 0.75), 1, -0.2)
        x.feuille(e, unit(rs.normal(0, 0.35, 3) + (0, 0, 1)), np.array((0, 1.0, 0)), 0.038, 0.011, creme * (0.85, 0.9, 0.7), 1, -0.2)
    return x


# ------------------------------------------------------------------ figuier de Barbarie
def _largeur(u, W):
    """Contour d'une raquette : col étroit, plus large vers le haut, sommet rond."""
    u = np.clip(u, 0, 1)
    return W / 2 * np.maximum(np.sin(math.pi * u ** 1.12) ** 0.55 * (0.42 + 0.58 * np.clip(u * 2.2, 0, 1)), 0.16 * (u < 0.5))


class _Raquette:
    def __init__(s, o, U, N, L, W, T, courbe_):
        s.o, s.L, s.W, s.T, s.courbe = np.asarray(o, float), L, W, T, courbe_
        s.U = unit(U)
        s.N = unit(N - s.U * (N @ s.U))
        s.S = np.cross(s.U, s.N)

    def pt(s, u, v, face):
        """u le long, v en travers (-1..1), face -1..1 (épaisseur). Tableaux admis."""
        u, v, face = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(face, float))
        ep = s.T / 2 * np.clip(np.sin(math.pi * np.clip(u * 0.9 + 0.05, 0, 1)), 0, 1) ** 0.35
        plat = np.clip(1 - np.abs(v) ** 2.6, 0, 1) ** 0.5
        d = face * ep * np.maximum(plat, 0.10) + s.courbe * s.L * (u - 0.5) ** 2
        return s.o + s.U * (s.L * u)[..., None] + s.S * (v * _largeur(u, s.W))[..., None] + s.N * d[..., None]


def _corps(x, r, c_haut, c_bas, rng, loin):
    nu, nv = (5, 3) if loin else (11, 7)
    q_ = np.arange(1, nu - 1) / (nu - 1)
    u = np.concatenate([[0.0], 0.45 * q_ + 0.55 * (0.5 - 0.5 * np.cos(math.pi * q_)), [1.0]])
    phi = np.linspace(0, TAU, 2 * (nv - 1), endpoint=False)
    U, PH = np.meshgrid(u, phi, indexing="ij")
    V = r.pt(U, np.cos(PH), np.sin(PH))
    V[-1] = r.pt(1.0, 0.0, 0.0)                                     # le sommet est fermé
    bruit = np.sin(U * 9 + PH * 3 + rng.uniform(0, 6)) * np.sin(U * 17 - PH * 5 + rng.uniform(0, 6))
    C = mel(np.zeros(U.shape + (3,)) + c_bas, c_haut, np.clip(U * 1.5, 0, 1)) * (1 + 0.12 * bruit)[..., None]
    C = mel(C, c_haut * np.array((1.25, 1.05, 0.7)), np.clip(np.abs(np.cos(PH)) ** 8, 0, 1) * 0.6)      # tranche plus jaune
    surface(x, V, np.clip(C, 0, 1), 0, (0.4, 0.4))


def _epines(x, r, rng, c_body):
    """Aréoles en quinconce sur les deux faces et la tranche : un coussinet brun clair et des épines pâles."""
    U, V, F = [], [], []
    rangs = 5
    for i in range(rangs):
        u = 0.20 + 0.72 * i / (rangs - 1)
        larg = float(_largeur(u, r.W))
        m = max(2, int(round(2 * larg / 0.055)))
        for j in range(m):
            v = -0.80 + 1.60 * (j + (0.75 if i % 2 else 0.25)) / m
            for face in (1, -1):
                U.append(u + rng.uniform(-0.02, 0.02))
                V.append(v + rng.uniform(-0.04, 0.04))
                F.append(face)
    for i in range(6):                                              # sur la tranche du haut
        U.append(0.55 + 0.42 * i / 5)
        V.append(0.99 if i % 2 else -0.99)
        F.append(0.3)
    U.append(0.99), V.append(0.0), F.append(0.4)
    U, V, F = np.array(U), np.array(V), np.array(F)
    n = len(U)
    face = np.sqrt(np.clip(1 - np.abs(V) ** 2.6, 0.05, 1))
    pt = r.pt(U, V, F / np.maximum(face, 0.1) * face)
    nor = unit(r.N * (F * (1 - np.abs(V) ** 4 * 0.9))[:, None] + r.S * (V * np.abs(V) ** 3)[:, None] + r.U * np.clip(U - 0.9, 0, 1)[:, None] * 6)
    pt = pt + nor * 0.0016
    t1 = unit(np.cross(nor, r.U))
    t2 = np.cross(nor, t1)
    s = 0.0048
    Vd = np.stack([pt - t1 * s, pt - t2 * s * 1.2, pt + t1 * s, pt + t2 * s * 1.2], 1)
    lot(x, Vd, [(0, 1, 2, 3)], (srgb("#B49260") * rng.uniform(0.7, 1.15, (n, 1)))[:, None, :], 1)
    blanc = srgb("#EDE4C8")
    for k in range(2):
        d = unit(nor * 0.8 + rng.normal(0, 0.55, (n, 3)) - HAUT * 0.25)
        lg = rng.uniform(0.014, 0.038, n)[:, None] * (1.0 if k == 0 else 0.62)
        lat = unit(np.cross(d, nor + 1e-4)) * 0.0010
        V3 = np.stack([pt - lat, pt + lat, pt + d * lg], 1)
        lot(x, V3, [(0, 1, 2)], (blanc * rng.uniform(0.8, 1.1, (n, 1)))[:, None, :], 1)


def _fleur_cactus(x, o, axe, c, rng, loin):
    """Coupe de pétales satinés, cœur d'étamines jaunes."""
    R_ = repere(axe, rng.uniform(0, TAU))
    a, u, v = R_[:, 0], R_[:, 1], R_[:, 2]
    for couche, (npet, ouv, lg, lum) in enumerate(((8, 0.95, 0.046, 0.92), (6, 0.55, 0.040, 1.15))):
        if loin and couche:
            break
        npet = 4 if loin else npet
        for j in range(npet):
            an = j * TAU / npet + couche * 0.4
            rad = u * math.cos(an) + v * math.sin(an)
            lat = -u * math.sin(an) + v * math.cos(an)
            d = unit(a * math.cos(ouv) + rad * math.sin(ouv))
            w = lg * (0.75 if loin else 0.34)
            m = o + d * lg * 0.6
            V = [o, m - lat * w, o + d * lg - lat * w * 0.45 + a * lg * 0.08, o + d * lg * 1.05, o + d * lg + lat * w * 0.45 + a * lg * 0.08, m + lat * w]
            x.ajoute(V, [(0, 1, 2, 3), (0, 3, 4, 5)], np.array([c * 0.75, c * lum, c * lum * 1.15, c * lum, c * lum * 1.15, c * lum]), 1)
    if not loin:
        for j in range(9):
            an, r = rng.uniform(0, TAU), rng.uniform(0, 0.010)
            b = o + (u * math.cos(an) + v * math.sin(an)) * r + a * 0.008
            e = b + a * rng.uniform(0.010, 0.020)
            x.ajoute([b - u * 0.002, b + u * 0.002, e + v * 0.0025, e - v * 0.0025], [(0, 1, 2, 3)], srgb("#F2C838"), 1)


def _fruit(x, o, axe, c, rng, loin):
    """Figue de Barbarie : ovoïde au sommet creux."""
    R_ = repere(axe, rng.uniform(0, TAU))
    a, u, v = R_[:, 0], R_[:, 1], R_[:, 2]
    prof = ((0.0, 0.006), (0.010, 0.014), (0.026, 0.0185), (0.042, 0.015), (0.047, 0.008), (0.042, 0.0012))
    n = 4 if loin else 9
    if loin:
        prof = (prof[0], prof[2], prof[5])
    V = np.array([[o + a * z + (u * math.cos(j * TAU / n) + v * math.sin(j * TAU / n)) * r for j in range(n)] for z, r in prof])
    C = np.zeros(V.shape) + c
    C[-1 if loin else 4:] *= 0.45
    surface(x, V, C * rng.uniform(0.85, 1.15), 0, (0.2, 0.2))


def figuier(nom, p, rng, loin=False):
    """Opuntia : des raquettes plantées les unes sur la tranche des autres, aréoles à épines claires, fleurs ou figues."""
    x = M()
    rs, rd = gen(rng), gen(rng)
    n, H, R = p["raquettes"], p["h"], p["rayon"]
    k = min(1.0, 0.62 + H * 0.48)
    raq, niveaux, parents = [], [], []

    def place(r):
        for t in (0.35, 0.65, 0.95):
            z = float(r.pt(t, 0, 0)[2])
            if z < -0.01 or z > H * 1.02:
                return False
        c = r.pt(0.6, 0, 0)
        for o2 in raq:
            if np.linalg.norm(c - o2.pt(0.6, 0, 0)) < 0.34 * (r.W + o2.W) / 2 + 0.015:
                return False
        return True

    def forme(o, U, N, f=1.0):
        L = rs.uniform(0.23, 0.32) * k * f
        return _Raquette(o, U, N, L, L * rs.uniform(0.80, 0.98), rs.uniform(0.034, 0.048) * k, rs.uniform(-0.14, 0.14))

    # un seul pied : quelques raquettes serrées au centre ; toutes les autres naissent sur la tranche d'une raquette
    nb = max(3, n // 7)
    a0 = rs.uniform(0, TAU)
    for i in range(nb):
        a = a0 + i * TAU / nb + rs.uniform(-0.4, 0.4)
        d = np.array((math.cos(a), math.sin(a), 0.0))
        N = np.array((math.cos(a + rs.uniform(-1.2, 1.2)), math.sin(a + rs.uniform(-1.2, 1.2)), rs.uniform(-0.1, 0.3)))
        raq.append(forme(d * R * 0.09 + (0, 0, -0.03), d * rs.uniform(0.35, 1.0) + HAUT, N, 1.08))
        niveaux.append(0)
        parents.append(-1)
    essais = 0
    while len(raq) < n and essais < 8000:
        essais += 1
        i = int(rs.integers(len(raq)))
        if niveaux[i] > 3 or rs.random() < 0.16 * niveaux[i] or parents.count(i) > 2:
            continue
        m = raq[i]
        u = rs.uniform(0.66, 0.98)
        v = rs.choice((-1.0, 1.0)) * rs.uniform(0.25, 1.0) * np.clip((1.02 - u) * 5, 0.2, 1)
        o = m.pt(u, v, 0)
        sortie = unit(m.U * (u - 0.45) + m.S * v * 0.75)
        d0 = np.array((o[0], o[1], 0.0))
        d0 = d0 / (np.linalg.norm(d0) + 1e-9)
        U = unit(sortie + HAUT * rs.uniform(-0.25, 0.9) + d0 * rs.uniform(0.0, 0.75) + rs.normal(0, 0.25, 3))
        a = rs.uniform(-1.25, 1.25)
        N = m.N * math.cos(a) + np.cross(U, m.N) * math.sin(a)
        r = forme(o - U * 0.012, U, N, 1.0 - 0.06 * niveaux[i])
        if math.hypot(*r.pt(0.9, 0, 0)[:2]) > R * 1.02 or not place(r):
            continue
        raq.append(r)
        niveaux.append(niveaux[i] + 1)
        parents.append(i)
    vert = srgb("#647C5A")
    for i, r in enumerate(raq):
        ton = rs.random()
        c = vert * rs.uniform(0.85, 1.15)
        if ton > 0.84:
            c = mel(c, srgb("#83845A"), 0.8)                         # vieille raquette jaunie
        elif ton < 0.3:
            c = mel(c, srgb("#687F72"), 0.8)                         # jeune, bleutée
        if niveaux[i] == 0:
            c = mel(c, srgb("#7E775C"), 0.45)
        if rs.random() < 0.12:
            c = mel(c, srgb("#80606A"), 0.4)                         # teinte violacée de sécheresse
        _corps(x, r, c, c * 0.72, rd, loin)
        if not loin:
            _epines(x, r, rd, c)
    # fleurs ou fruits au bord des raquettes du haut
    hautes = sorted(range(len(raq)), key=lambda i: -float(raq[i].pt(0.95, 0, 0)[2]))[:max(3, n // 3)]
    rose, pourpre = srgb("#CE3862"), srgb("#8E2846")
    for q, i in enumerate(hautes):
        r = raq[i]
        fleur = q % 3 != 2
        for j in range(int(rs.integers(1, 4))):
            v = -0.75 + 0.75 * j + rs.uniform(-0.2, 0.2)
            u = 0.985 - 0.07 * v * v
            o = r.pt(u, v, 0)
            axe = unit(r.U + r.S * v * 0.45 + HAUT * 0.4)
            if fleur and j != 2:
                if not loin:
                    _fruit(x, o - axe * 0.006, axe, mel(vert, rose, 0.35), rd, True)          # l'ovaire sous la fleur
                _fleur_cactus(x, o + axe * 0.026, axe, rose * rs.uniform(0.85, 1.15), rd, loin)
            else:
                _fruit(x, o - axe * 0.005, axe, pourpre * rs.uniform(0.8, 1.3), rd, loin)
    return x


# ------------------------------------------------------------------ armoise et éphédra
def armoise(nom, p, rng, loin=False):
    """Grande armoise : bois gris tortueux visible au pied, rameaux dressés, petites feuilles en coin gris-vert argenté,
    quelques hampes pailletées au-dessus."""
    x = M()
    rs, rd = gen(rng), gen(rng)
    H, R = p["h"], p["rayon"]
    bois, bois2 = srgb("#8E8272"), srgb("#46382C")
    squel = []
    a0 = rs.uniform(0, TAU)
    for i in range(6):
        a = a0 + i * TAU / 6 + rs.uniform(-0.4, 0.4)
        d = (math.cos(a) * rs.uniform(0.4, 1.0), math.sin(a) * rs.uniform(0.4, 1.0), 1.0)
        P = courbe((0.03 * math.cos(a), 0.03 * math.sin(a), -0.05), d, H * rs.uniform(0.38, 0.55), 5, rs, 0.04, 0.30)
        r0 = 0.033 * H / 0.85 * rs.uniform(0.75, 1.2)
        fut_torse(x, P, [r0, r0 * 0.7, r0 * 0.4], 4 if loin else 7, np.random.default_rng(int(rs.integers(1 << 31))), bois, bois2, 2,
                  pas=0.25 if loin else 0.06, cannel=3, prof=0.5, vrille=6.0)
        for t in (0.35, 0.6, 0.85, 1.0):
            squel.append(point(P, t)[0])
    cibles = []
    ph = rs.uniform(0, TAU, 2)
    n_c = int(46 * min(1.0, 0.45 + R))
    for essai in range(1500):
        if len(cibles) >= n_c:
            break
        a, q = rs.uniform(0, TAU), math.sqrt(rs.random())
        bos = 1 + 0.2 * math.sin(2 * a + ph[0]) + 0.13 * math.sin(5 * a + ph[1])
        top = H * 0.90 * math.sqrt(max(0.08, 1 - 0.75 * q * q)) * (0.9 + 0.12 * math.sin(3 * a + q * 7 + ph[1]))
        z = top * rs.uniform(0.45, 1.0)
        c = np.array((R * q * bos * math.cos(a) * 0.93, R * q * bos * math.sin(a) * 0.93, z))
        if z < 0.13 * H / 0.85 or any(np.linalg.norm(c - c2) < 0.095 * H / 0.85 for c2 in cibles):
            continue
        cibles.append(c)
    for i in range(9):                                              # pousses basses autour du pied
        a = i * 0.7 + rs.uniform(-0.3, 0.3)
        q = R * rs.uniform(0.3, 0.72)
        cibles.append(np.array((q * math.cos(a), q * math.sin(a), H * rs.uniform(0.16, 0.34))))
    gris = [srgb("#909C7C"), srgb("#9CA68A"), srgb("#7A8766"), srgb("#949C74")]
    for c in cibles:
        d = [np.linalg.norm(q - c) + 1.2 * max(0.0, q[2] - c[2] + 0.06) for q in squel]
        q = squel[int(np.argmin(d))]
        mi = (q + c) / 2 + rs.normal(0, 0.035, 3) - (0, 0, 0.02)
        P = np.array([q, mi, c, c + unit(c - mi + (0, 0, 0.12)) * rs.uniform(0.05, 0.11)])
        if not loin:
            brindille(x, P, 0.0075, 0.0018, mel(bois, bois2, rs.random() * 0.6), 2, 4)
        elif rs.random() < 0.35:
            brindille(x, P[::2], 0.007, 0.003, bois, 2)
        squel.append(mi)
        ton = gris[rs.integers(4)] * rs.uniform(0.88, 1.12)
        n = 10 if loin else int(100 * (H / 0.85) ** 0.3)
        t = rd.uniform(0.0, 1.0, n)
        o = np.where((t < 0.5)[:, None], mi + (c - mi) * np.clip(t * 2.2 - 0.1, 0, 1)[:, None], c + (P[3] - c) * ((t - 0.5) * 2)[:, None])
        o = o + rd.normal(0, 0.026, (n, 3))
        d = unit(rd.normal(0, 0.55, (n, 3)) + (0, 0, 0.8) + unit(c - q) * 0.4)
        s = unit(np.cross(d, rd.normal(0, 1, (n, 3))))
        L = rd.uniform(0.032, 0.052, (n, 1)) * (2.9 if loin else 1.0)
        V = np.stack([o, o + d * L + s * L * 0.17, o + d * L - s * L * 0.17], 1)
        col = ton * rd.uniform(0.82, 1.2, (n, 1)) * (0.8 + 0.35 * np.clip((o[:, 2] / H), 0, 1))[:, None]
        lot(x, V, [(0, 1, 2)], col[:, None, :], 0)
    # hampes florales dressées, pailletées de boutons jaunâtres
    paille = srgb("#CCBE80")
    hautes = sorted(cibles, key=lambda c: -c[2])[:int(len(cibles) * 0.55)]
    for c in hautes:
        for j in range(1 if loin else 2):
            b = c + rs.normal(0, 0.035, 3)
            e = b + (rs.normal(0, 0.03), rs.normal(0, 0.03), rs.uniform(0.15, 0.28) * H / 0.85)
            e[2] = min(e[2], H * 1.1)
            if loin:
                x.ajoute([b - (0.006, 0, 0), b + (0.006, 0, 0), e], [(0, 1, 2)], paille * 0.9, 1)
                continue
            brindille(x, [b, (b + e) / 2 + rs.normal(0, 0.008, 3), e], 0.0028, 0.001, srgb("#9A9A70"), 1)
            m = 8
            t = rd.uniform(0.3, 1.0, (m, 1))
            o = b + (e - b) * t + rd.normal(0, 0.007, (m, 3))
            s = 0.0078
            V = np.stack([o - (s, 0, 0), o + (0, s, 0), o + (s, 0, 0), o + (0, 0, s * 1.8)], 1)
            lot(x, V, [(0, 1, 3), (1, 2, 3)], (paille * rd.uniform(0.75, 1.2, (m, 1)))[:, None, :], 1)
    return x


def ephedra(nom, p, rng, loin=False):
    """Thé mormon : une gerbe de tiges vertes articulées, sans feuilles, ramifiées aux nœuds, sur une souche brune."""
    x = M()
    rs = gen(rng)
    H, R = p["h"], p["rayon"]
    vert, jaune, brun = srgb("#829662"), srgb("#989A68"), srgb("#705C44")
    segments = []                                                   # (a, b, r0, r1, niveau)

    def tige_(o, d, L, niv):
        d = unit(d)
        e = o + d * L
        e[2] = min(e[2], H * rs.uniform(0.9, 1.03))
        segments.append((o, e, niv))
        if niv >= 3:
            return
        for k in range(3 if niv < 2 else 2):
            t = 1.0 if k == 0 else rs.uniform(0.55, 1.0)
            b = o + (e - o) * t
            d2 = unit(d + rs.normal(0, 0.55, 3) + (0, 0, 0.50))
            tige_(b, d2, L * rs.uniform(0.62, 0.9), niv + 1)

    for i in range(16):
        a = i * 2.39996 + rs.uniform(-0.3, 0.3)
        q = math.sqrt((i + 0.5) / 16)
        o = np.array((0.09 * q * math.cos(a), 0.09 * q * math.sin(a), -0.03))
        d = (math.cos(a) * q * R / H, math.sin(a) * q * R / H, 1.0)
        tige_(o, d, H * rs.uniform(0.22, 0.36), 0)
    rayons = (0.0095, 0.0058, 0.0042, 0.0031, 0.0023)
    for i, (a, b, niv) in enumerate(segments):
        c = vert * rs.uniform(0.8, 1.2)
        if rs.random() < 0.16:
            c = jaune * rs.uniform(0.85, 1.1)
        if niv == 0:
            c = mel(brun, vert, 0.25)
        if loin:
            if i % 4:
                continue
            u = unit(np.cross(b - a, (0.3, 0.9, 0.2))) * 0.011
            v = unit(np.cross(b - a, u)) * 0.011
            e = a + (b - a) * 1.25
            x.ajoute([a - u, a + u, e], [(0, 1, 2)], c, 1)
            x.ajoute([a - v, a + v, e], [(0, 1, 2)], c, 1)
            continue
        r0, r1 = rayons[niv], rayons[niv + 1]
        C = np.array([c * 0.7, c * 1.12])
        x.tube([a, b], [r0, r1 * 1.05], 3, C, 1)
    if not loin:                                                    # gaines brunes aux articulations
        S_ = [sg for sg in segments if sg[2] > 0]
        A_, B_ = np.array([sg[0] for sg in S_]), np.array([sg[1] for sg in S_])
        t = unit(B_ - A_)
        u = unit(np.cross(t, (0.31, 0.77, 0.55)))
        v = np.cross(t, u)
        rn = np.array([rayons[sg[2]] * 1.65 for sg in S_])[:, None]
        V = np.stack([A_ + u * rn, A_ + (-u / 2 + v * 0.87) * rn, A_ + (-u / 2 - v * 0.87) * rn, A_ + t * rn * 2.6, A_ - t * rn * 1.2], 1)
        k_ = np.arange(len(S_)) % 3 != 2
        lot(x, V[k_], [(0, 1, 3), (1, 2, 3), (2, 0, 3), (1, 0, 4)], (brun * rs.uniform(0.55, 1.0, (int(k_.sum()), 1)))[:, None, :], 1)
        for i_ in np.nonzero(~k_)[0][::3]:                            # cônes mâles, en petites grappes
            for j_ in range(3):
                o_ = A_[i_] + rs.normal(0, 0.007, 3)
                s_ = 0.0055
                x.ajoute([o_ - (s_, 0, 0), o_ + (0, s_, 0), o_ + (s_, 0, 0), o_ + (0, 0, s_ * 1.5)], [(0, 1, 3), (1, 2, 3)],
                         srgb("#C0A852") * rs.uniform(0.8, 1.15), 1)
    for i in range(3 if loin else 9):                                # souche
        a = i * 0.7
        P = courbe((0.0, 0.0, -0.05), (math.cos(a), math.sin(a), 1.0), H * 0.14, 3, rs, 0.0, 0.3)
        brindille(x, P, 0.022, 0.008, brun * rs.uniform(0.6, 1.0), 1, 3 if loin else 5)
    return x


# ------------------------------------------------------------------ herbe grama, virevoltant, fleurs
def grama(nom, p, rng, loin=False):
    """Herbe grama : feuilles fines et frisées en touffe basse, chaumes portant des épis « en cil » presque horizontaux."""
    x = M()
    rs = gen(rng)
    H, R, n = p["h"], p["rayon"], p["n"]
    paille, pale, gris = srgb("#C8A660"), srgb("#DCC488"), srgb("#96905C")
    for i in range(n // 3 if loin else n):
        a, q = rs.uniform(0, TAU), math.sqrt(rs.random())
        o = np.array((R * 0.45 * q * math.cos(a), R * 0.45 * q * math.sin(a), -0.022))
        a2 = a + rs.normal(0, 0.7)
        c = mel(paille, gris, rs.random() ** 2) * rs.uniform(0.7, 1.2)
        h = H * rs.uniform(0.25, 0.62)
        x.lame(o, (math.cos(a2), math.sin(a2)), h, rs.uniform(0.3, 1.3) * R / H * 0.8, 0.0075 if loin else 0.0021, c * 0.65, c * 1.1,
               rs, 2 if loin else 3, 0, rs.normal(0, 1.2))
    for i in range(0 if loin else n // 2):                          # feuilles basses qui frisent
        a, q = rs.uniform(0, TAU), math.sqrt(rs.random())
        o = np.array((R * 0.5 * q * math.cos(a), R * 0.5 * q * math.sin(a), -0.022))
        d = np.array((math.cos(a), math.sin(a), 0.0))
        lg, h = R * rs.uniform(0.3, 0.75), H * rs.uniform(0.10, 0.24)
        u = np.array((-d[1], d[0], 0.0)) * 0.0022
        m1 = o + d * lg * 0.4 + (0, 0, h + 0.022)
        m2 = o + d * lg * 0.8 + (rs.normal(0, 0.02), rs.normal(0, 0.02), h * 0.9 + 0.022)
        e = m2 + (rs.normal(0, 0.025), rs.normal(0, 0.025), -h * 0.5)
        x.ajoute([o - u, o + u, m1 - u, m1 + u, m2 - u * 0.7, m2 + u * 0.7, e], [(0, 1, 3, 2), (2, 3, 5, 4), (4, 5, 6)],
                 mel(pale, gris, rs.random()) * rs.uniform(0.6, 1.0), 0)
    for i in range(0 if loin else n // 6):                          # brins morts de l'an passé, gris, couchés
        a = rs.uniform(0, TAU)
        d = np.array((math.cos(a), math.sin(a), 0.0))
        u = np.array((-d[1], d[0], 0.0)) * 0.0016
        o = d * R * rs.uniform(0.1, 0.4)
        e = d * R * rs.uniform(0.8, 1.15) + (0, 0, 0.004)
        x.ajoute([o - u + (0, 0, -0.012), o + u + (0, 0, -0.012), e], [(0, 1, 2)], srgb("#A89C84") * rs.uniform(0.6, 1.1), 0)
    for i in range(6 if loin else int(n * 0.36)):
        a, q = rs.uniform(0, TAU), math.sqrt(rs.random())
        o = np.array((R * 0.35 * q * math.cos(a), R * 0.35 * q * math.sin(a), -0.022))
        d = np.array((math.cos(a), math.sin(a), 0.0))
        h = H * rs.uniform(0.62, 1.05)
        pen = rs.uniform(0.08, 0.5)
        P = [o + d * pen * h * t ** 1.8 + (0, 0, h * t * (1 - 0.12 * t)) for t in np.linspace(0, 1, 4)]
        c = mel(paille, pale, rs.random()) * rs.uniform(0.85, 1.1)
        if loin:
            u = np.array((-d[1], d[0], 0.0)) * 0.0035
            x.ajoute([P[0] - u, P[0] + u, P[-1]], [(0, 1, 2)], c * 0.8, 0)
        else:
            x.tube(P, [0.0017, 0.0014, 0.0011, 0.0008], 3, c * 0.85, 0)
        for k in range(1 if loin else (2 if rs.random() < 0.5 else 1)):
            b = P[-1] - (P[-1] - P[-2]) * 0.55 * k
            an = a + rs.uniform(-1.6, 1.6) + k * 2.0
            e = np.array((math.cos(an), math.sin(an), 0.0))
            lg = rs.uniform(0.028, 0.048) * (H / 0.34) ** 0.5
            ep = [b + e * lg * t + (0, 0, lg * (0.5 * t - 0.75 * t * t)) for t in np.linspace(0, 1, 6)]
            bas = np.array((0.0, 0.0, -1.0))
            coul = mel(paille, srgb("#A88858"), rs.random()) * rs.uniform(0.9, 1.2)
            if loin:
                x.ajoute([ep[0], ep[5], ep[3] + bas * 0.014], [(0, 1, 2)], coul, 0)
                continue
            for j in range(5):                                      # les dents du peigne, toutes du même côté
                x.ajoute([ep[j] + (0, 0, 0.0012), ep[j + 1] + (0, 0, 0.0012), ep[j] + bas * 0.011 + e * 0.004],
                         [(0, 1, 2)], coul * rs.uniform(0.9, 1.15), 0)
    return x


def virevoltant(nom, p, rng, loin=False):
    """Buisson roulant sec : une boule de rameaux fins qui partent du cœur et se recourbent en coque, très enchevêtrés."""
    x = M()
    R = p["r"]
    cen = np.array((0.0, 0.0, R * 0.90))
    pale, brun = srgb("#C2A470"), srgb("#8A6E4A")

    def borne(q, lim):
        v = q - cen
        d = np.linalg.norm(v * (1, 1, 1.08))
        return cen + v * min(1.0, lim * R / (d + 1e-9))

    def chemin(o, d, L, n, tors, lim, rappel=0.62):
        P = [o]
        d = unit(d)
        for i in range(n):
            v = P[-1] - cen
            ecart = np.linalg.norm(v) / R
            v = unit(v)
            d = d + rng.normal(0, tors, 3)
            if ecart > rappel:                                       # près du bord : la route tourne le long de la coque
                d = d - v * max(0.0, d @ v) * min(1.0, (ecart - rappel) * 4) - v * max(0.0, ecart - 0.9) * 2
            d = unit(d)
            P.append(borne(P[-1] + d * L / n, lim))
        return np.array(P)

    def ruban(P, w, c):
        u = unit(np.cross(P[-1] - P[0], rng.normal(0, 1, 3))) * w
        V = []
        for i, pt in enumerate(P):
            f = 1 - 0.55 * i / (len(P) - 1)
            V += [pt - u * f, pt + u * f]
        x.ajoute(V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(P) - 1)], c, 0)

    for i in range(170):                                             # fouillis intérieur
        o = cen + unit(rng.normal(0, 1, 3)) * R * rng.uniform(0.15, 0.8)
        Q = chemin(o, rng.normal(0, 1, 3), R * rng.uniform(0.3, 0.7), 3, 0.6, 0.95, 0.7)
        ruban(Q, 0.0017 * R / 0.36, mel(pale, brun, rng.random()) * rng.uniform(0.8, 1.1))
    mains = 34
    for i in range(mains):
        z = 1 - 2 * (i + 0.5) / mains
        a = i * 2.39996
        v = np.array((math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z))
        P = chemin(cen + rng.normal(0, 0.22 * R, 3), v + rng.normal(0, 0.5, 3), R * rng.uniform(0.9, 1.4), 6, 0.30, 0.97)
        c = mel(pale, brun, rng.random() * 0.8)
        x.tube(P, np.linspace(0.0060, 0.0018, len(P)) * R / 0.36, 3, c, 0)
        for j in range(5):
            b, e = point(P, rng.uniform(0.2, 1.0))
            Q = chemin(b, e * 0.3 + rng.normal(0, 1, 3), R * rng.uniform(0.45, 0.9), 4, 0.38, 1.02, 0.7)
            c2 = mel(pale, brun, rng.random() * 0.6) * rng.uniform(0.9, 1.15)
            ruban(Q, 0.0024 * R / 0.36, c2)
            for k in range(3):
                b2, e2 = point(Q, rng.uniform(0.1, 1.0))
                Q2 = chemin(b2, e2 * 0.3 + rng.normal(0, 1, 3), R * rng.uniform(0.14, 0.36), 2, 0.55, 1.07, 0.8)
                ruban(Q2, 0.0015 * R / 0.36, c2 * rng.uniform(0.95, 1.2))
                if k == 0 and j < 2:                                 # petites bractées sèches et piquantes
                    for t_ in (0.55, 1.0):
                        o_, e_ = point(Q2, t_ * 0.98)
                        d_ = unit(e_ + rng.normal(0, 0.9, 3))
                        u_ = unit(np.cross(d_, rng.normal(0, 1, 3))) * 0.0042 * R / 0.36
                        x.ajoute([o_ - u_, o_ + u_, borne(o_ + d_ * 0.017 * R / 0.36, 1.08)], [(0, 1, 2)], mel(pale, brun, 0.45) * rng.uniform(0.8, 1.2), 0)
    return x


def fleur_desert(nom, p, rng, loin=False):
    """Castilléja (plumeaux de bractées rouges) ou sphéralcée (coupes orange, feuillage gris)."""
    x = M()
    rs = gen(rng)
    H, R = p["h"], p["rayon"]
    sph = p["genre"] == "sphaeralcea"
    n = 12 if sph else 14
    for i in range(2 if loin else 22):                              # feuilles du pied, étalées
        a = i * 2.39996 + rs.uniform(-0.3, 0.3)
        d = np.array((math.cos(a), math.sin(a), rs.uniform(0.15, 0.9)))
        o = np.array((math.cos(a) * 0.012, math.sin(a) * 0.012, -0.022))
        L = R * rs.uniform(0.35, 0.65)
        diamant(x, o, d, HAUT, L * (1.5 if loin else 1.0), L * (0.22 if sph else 0.09),
                (srgb("#8E9C80") if sph else srgb("#6E8448")) * rs.uniform(0.7, 1.05), 0)
    for i in range(n):
        a, q = i * 2.39996 + rs.uniform(-0.3, 0.3), math.sqrt((i + 0.5) / n)
        o = np.array((R * 0.28 * q * math.cos(a), R * 0.28 * q * math.sin(a), -0.022))
        d = np.array((math.cos(a), math.sin(a), 0.0))
        h = H * rs.uniform(0.66, 1.02) * (1 - 0.12 * q)
        e = o + d * R * 0.75 * q + (0, 0, h)
        P = np.array([o, o + d * R * 0.45 * q + (0, 0, h * 0.5), e])
        vert = (srgb("#8E9C80") if sph else srgb("#6E8448")) * rs.uniform(0.85, 1.2)
        if loin:
            u = np.array((-d[1], d[0], 0.0)) * 0.004
            x.ajoute([o - u, o + u, P[1]], [(0, 1, 2)], vert, 0)
            x.ajoute([P[1] - u, P[1] + u, e], [(0, 1, 2)], vert, 0)
        else:
            x.tube(P, [0.0034, 0.0027, 0.0017], 3, vert * 0.85, 0)
        for j in range((3 if sph else 1) if loin else (7 if sph else 10)):
            t = rs.uniform(0.08, 0.72 if sph else 0.82)
            b, _ = point(P, t)
            an = rs.uniform(0, TAU)
            f = np.array((math.cos(an), math.sin(an), rs.uniform(0.1, 0.8)))
            c = vert * rs.uniform(0.85, 1.2)
            if sph:                                                 # petite feuille à trois lobes, sur un court pétiole
                for k, lf in ((-0.75, 0.66), (0.0, 1.0), (0.75, 0.66)):
                    f2 = np.array((math.cos(an + k), math.sin(an + k), f[2]))
                    diamant(x, b, f2, HAUT, (0.05 if loin else 0.034) * lf, (0.015 if loin else 0.0085) * lf, c, 0)
                    if loin:
                        break
            else:
                diamant(x, b, f + (0, 0, 0.5), HAUT, 0.06 if loin else 0.048, 0.009 if loin else 0.0044, c, 0)
        if sph:
            orange = srgb("#E87424")
            nf = 3 if loin else int(rs.integers(6, 10))
            for j in range(nf):
                t = 1.0 - 0.45 * j / nf
                b, ax = point(P, t)
                an = j * 2.39996 + a
                rad = np.array((math.cos(an), math.sin(an), 0.0))
                f = b + rad * rs.uniform(0.008, 0.022) + (0, 0, rs.uniform(-0.004, 0.012))
                if not loin:                                        # le pédoncule qui porte la corolle
                    for u_ in (unit(np.cross(f - b, HAUT)) * 0.0026, HAUT * 0.0026):
                        x.ajoute([b - u_, b + u_, f], [(0, 1, 2)], vert, 0)
                axe = unit(rad * rs.uniform(0.4, 1.0) + HAUT * rs.uniform(0.35, 1.0))
                c = orange * rs.uniform(0.85, 1.2)
                if j == 0 or rs.random() < 0.15:                    # bouton
                    if loin:
                        continue
                    R_ = repere(axe, 0)
                    u, v = R_[:, 1] * 0.0045, R_[:, 2] * 0.0045
                    m = f + axe * 0.005
                    x.ajoute([f - axe * 0.002, m + u, m + v, m - u, m - v, f + axe * 0.014],
                             [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1), (5, 2, 1), (5, 3, 2), (5, 4, 3), (5, 1, 4)], mel(vert, c, 0.45), 1)
                    continue
                R_ = repere(axe, rs.uniform(0, TAU))
                if loin:
                    u, v = R_[:, 1] * 0.022, R_[:, 2] * 0.022
                    m = f + axe * 0.008
                    x.ajoute([m + u, m + v, m - u, m - v], [(0, 1, 2, 3)], c, 1)
                    continue
                for k in range(5):
                    an2 = k * TAU / 5
                    ra = R_[:, 1] * math.cos(an2) + R_[:, 2] * math.sin(an2)
                    la = -R_[:, 1] * math.sin(an2) + R_[:, 2] * math.cos(an2)
                    V = [f, f + axe * 0.0095 + ra * 0.0085 - la * 0.0085, f + axe * 0.0145 + ra * 0.0145, f + axe * 0.0095 + ra * 0.0085 + la * 0.0085]
                    x.ajoute(V, [(0, 1, 2), (0, 2, 3)], np.array([c * 0.8, c, c * 1.12, c]), 1)
                m = f + axe * 0.009
                x.ajoute([m + R_[:, 1] * 0.0032, m + R_[:, 2] * 0.0032, m - R_[:, 1] * 0.0032, m - R_[:, 2] * 0.0032], [(0, 1, 2, 3)], srgb("#F0C440"), 1)
        else:
            rouge = srgb("#C8281E")
            nb = 4 if loin else 20
            for j in range(nb):
                q2 = j / nb
                b = e + (0, 0, -0.052 + 0.058 * q2)
                an = j * 2.39996
                rad = np.array((math.cos(an), math.sin(an), 0.0))
                f = unit(rad * (0.85 - 0.6 * q2) + HAUT * (0.6 + 0.6 * q2))
                c = rouge * rs.uniform(0.8, 1.3)
                if q2 < 0.18:
                    c = mel(vert, c, 0.45)
                L = rs.uniform(0.024, 0.036) * (1.55 if loin else 1.0)
                diamant(x, b, f, rad, L, L * (0.26 if loin else 0.18), c, 1, 0.62)
                if not loin and j % 3 == 0:                          # lobes latéraux de la bractée
                    lat = np.array((-rad[1], rad[0], 0.0))
                    for s_ in (1, -1):
                        diamant(x, b + f * L * 0.42, f + lat * s_ * 0.8, rad, L * 0.46, L * 0.08, c * 1.08, 1)
                if not loin and j % 5 == 3:                          # fleur tubulaire jaune verdâtre
                    diamant(x, b, f + HAUT * 0.3, rad, L * 1.25, 0.0028, srgb("#C4BC52"), 1, 0.8)
    return x


# ------------------------------------------------------------------ bois blanchi et crâne
def branche_blanche(nom, p, rng, loin=False):
    """Branche morte de genévrier couchée, blanchie, tordue et fourchue."""
    x = M()
    L = p["L"]
    c = srgb("#AC9E88")
    g = lambda: np.random.default_rng(int(rng.integers(1 << 31)))
    P = courbe((-L / 2, 0, 0.055), (1, 0.15, 0.0), L, 7, rng, 0.0, 0.20)
    P[:, 2] = np.clip(P[:, 2], 0.03, 0.17)
    P[:, :2] -= P[:, :2].mean(0)
    anneaux = []
    fut_torse(x, P, [0.044, 0.049, 0.039, 0.027, 0.009], 18, g(), c * 0.85, c * 0.14, 0, pas=0.07, cannel=4, prof=0.5, vrille=5.0, noeuds=0.24,
              lobes=0.3, patine=1.0, bouts=anneaux)
    torons(x, P, [0.049, 0.055, 0.042, 0.029, 0.010], 5, rng, c * 1.03, c * 0.24, 0, vrille=5.0, pas=0.085, cotes=7, gros=0.34)
    for i, t in enumerate((0.0, 0.18, 0.36, 0.52, 0.68, 0.84)):
        o, e = point(P, t)
        cote = 1 if i % 2 else -1
        if t == 0.0:
            d, lg, r = (-1.0, cote * 0.5, 0.25), 0.2, 0.045
        else:
            lat = np.array((-e[1], e[0], 0.0)) * cote
            d, lg, r = e * 0.7 + lat + (0, 0, rng.uniform(-0.1, 0.5)), rng.uniform(0.25, 0.65), 0.033 * (1 - 0.55 * t)
        Q = courbe(o, d, lg, 4, rng, -0.06, 0.28)
        Q[:, 2] = np.clip(Q[:, 2], 0.0, 0.34)
        fut_torse(x, Q, [r * 1.1, r * 0.75, r * 0.4, 0.004], 8, g(), c * rng.uniform(0.85, 1.15), c * 0.3, 0, pas=0.085, cannel=3, prof=0.4,
                  vrille=6.0, lobes=0.2, patine=0.9)
        for j in range(int(rng.integers(1, 4))):
            o2, e2 = point(Q, rng.uniform(0.3, 0.9))
            Q2 = courbe(o2, e2 + rng.normal(0, 0.8, 3), rng.uniform(0.07, 0.22), 3, rng, -0.05, 0.3)
            Q2[:, 2] = np.clip(Q2[:, 2], -0.01, 0.4)
            brindille(x, Q2, r * 0.28, 0.0015, c * rng.uniform(0.75, 1.1), 0, 4)
    for t, bague in zip((0.0, 1.0), anneaux):                        # bouts éclatés : un moyeu sombre et des échardes en couronne
        o, e = point(P, t)
        e = e * (1 if t else -1)
        cen = bague.mean(0) + e * 0.012
        n = len(bague)
        for j in range(n):
            a_, b_ = bague[j], bague[(j + 1) % n]
            x.ajoute([a_, b_, cen], [(0, 1, 2)], c * rng.uniform(0.25, 0.5), 0)
            if t == 0.0 and j % 2 == 0:
                c_ = bague[(j + 2) % n]
                pt = b_ + e * rng.uniform(0.02, 0.11) - (b_ - cen) * rng.uniform(0.0, 0.3)
                pt[2] = max(pt[2], -0.02)
                x.ajoute([a_, b_, c_, pt, b_ - (b_ - cen) * 0.3], [(0, 1, 3), (1, 2, 3), (0, 3, 4), (3, 2, 4)], c * rng.uniform(0.55, 1.15), 0)
    return x


def crane(nom, p, rng, loin=False):
    """Crâne de bovin blanchi, à demi enfoui : front large, orbites à bourrelet, cavité nasale, chevilles et cornes."""
    x = M()
    k = p["L"] / 0.5
    os_, ombre = srgb("#E0D8C4"), srgb("#3A2C20")
    # profil : s (0 nuque, 1 museau), demi-largeur, dessus, dessous
    prof = np.array(((0.00, 0.040, 0.050, -0.010), (0.04, 0.095, 0.092, -0.045), (0.10, 0.108, 0.100, -0.062), (0.20, 0.096, 0.088, -0.066),
                     (0.31, 0.122, 0.090, -0.068), (0.40, 0.108, 0.084, -0.068), (0.48, 0.074, 0.070, -0.064), (0.60, 0.062, 0.060, -0.054),
                     (0.72, 0.047, 0.047, -0.040), (0.82, 0.043, 0.038, -0.030), (0.90, 0.050, 0.030, -0.024), (0.965, 0.040, 0.021, -0.016),
                     (1.00, 0.012, 0.008, -0.006)))
    ns, na = 48, 40
    s = np.linspace(0, 1, ns)
    w, ht, hb = (np.interp(s, prof[:, 0], prof[:, i]) for i in (1, 2, 3))
    a = np.linspace(0, TAU, na, endpoint=False)                      # 0 : flanc droit, pi/2 : dessus
    A, S = np.meshgrid(a, s)
    ca, sa = np.cos(A), np.sin(A)
    expo = 0.72
    X = S * 0.5
    Y = w[:, None] * np.sign(ca) * np.abs(ca) ** expo
    Z = np.where(sa > 0, ht[:, None] * np.abs(sa) ** expo, -hb[:, None] * -np.abs(sa) ** 0.9)
    V = np.stack([X, Y, Z], -1)
    centre = np.stack([X, np.zeros_like(Y), np.zeros_like(Z)], -1)
    C = np.zeros(A.shape + (3,)) + os_
    f = rng.uniform(0, TAU, 6)
    bruit = np.sin(S * 23 + 3 * A + f[0]) * np.sin(S * 9 - 5 * A + f[1]) + 0.5 * np.sin(S * 61 + 11 * A + f[2])
    C = mel(C, srgb("#B4A486"), np.clip(bruit * 0.9 - 0.1, 0, 1))
    C = mel(C, srgb("#F0EADA"), np.clip(sa - 0.5, 0, 1) * 1.2 * np.clip(0.6 + bruit, 0, 1))
    C = mel(C, srgb("#9A8468"), np.clip(-sa * 1.5, 0, 1))
    # taches de terre et de soleil, piqûres, fêlures
    tache = np.sin(S * 14 + 2 * A + f[3]) * np.sin(S * 7 - 3 * A + f[4])
    C = mel(C, srgb("#B8955E"), np.clip(tache * 1.7 - 0.55, 0, 1))
    C = mel(C, srgb("#8E8270"), np.clip(-tache * 1.5 - 0.7, 0, 1))
    C = C * (1 + rng.normal(0, 0.11, S.shape))[..., None] * np.array((1.0, 0.97, 0.92))
    felure = np.clip(1 - np.abs(np.sin(9 * A + 5 * np.sin(S * 11 + f[5]))) * 7, 0, 1) * np.clip(np.sin(S * 19 + 4 * A) * 2 - 0.6, 0, 1)
    C = mel(C, srgb("#5C4A36"), felure * (sa > -0.2))
    # sutures : lignes en dents fines
    zig = 0.010 * np.sin(X * 420) + 0.006 * np.sin(X * 970 + 1)
    sut = (np.abs(Y + zig * (S < 0.72)) < 0.0048) & (sa > 0) & (S > 0.08) & (S < 0.66)
    C = mel(C, srgb("#6E5A42"), sut * 0.8)
    for s0 in (0.20, 0.47):
        l = (np.abs(S - s0 - 0.05 * ca * ca - zig * 0.5) < 0.008) & (sa > 0.1)
        C = mel(C, srgb("#7A664C"), l * 0.7)
    # front un peu creux entre les orbites
    V[..., 2] -= 0.012 * np.exp(-((S - 0.30) / 0.11) ** 2 - (Y / 0.05) ** 2) * (sa > 0)
    # orbites
    for cote in (1, -1):
        o = np.array((0.168, cote * 0.090, 0.042))
        nor = unit((0.02, cote * 0.85, 0.52))
        d = V - o
        h = d @ nor
        lat = np.linalg.norm((d - h[..., None] * nor) * (0.88, 1, 1), axis=-1)
        dedans = np.clip((0.040 - lat) / 0.011, 0, 1) * (np.abs(h) < 0.07) * (np.sign(Y) * cote >= 0)
        V = V - (dedans ** 0.7 * 0.052)[..., None] * nor
        bord = np.exp(-((lat - 0.048) / 0.011) ** 2) * (np.abs(h) < 0.07) * (np.sign(Y) * cote >= 0)
        V = V + (bord * 0.013)[..., None] * nor
        C = mel(C, ombre, np.clip(dedans * 1.4 - 0.1, 0, 1))
        C = mel(C, ombre * 0.35, np.clip(dedans - 0.6, 0, 1) * 2)
        C = mel(C, srgb("#EEE6D2"), bord * 0.6)
        # fosse devant l'orbite et foramen
        fo = np.exp(-((S - 0.50) / 0.05) ** 2 - ((A - (math.pi / 2 - cote * 1.0)) / 0.3) ** 2)
        V = V + (centre - V) * (0.16 * fo)[..., None]
        trou = np.exp(-((S - 0.53) / 0.014) ** 2 - ((A - (math.pi / 2 - cote * 1.05)) / 0.10) ** 2)
        C = mel(C, ombre, np.clip(trou * 1.6 - 0.3, 0, 1))
    # cavité nasale : deux fentes sombres séparées par la cloison
    nas = np.clip((0.031 * np.sin(math.pi * np.clip((S - 0.63) / 0.31, 0, 1)) - np.abs(Y)) / 0.009, 0, 1) * (sa > 0)
    cloison = np.exp(-(Y / 0.0045) ** 2)
    V[..., 2] -= nas * 0.034 * (1 - 0.7 * cloison)
    C = mel(C, ombre, nas * (1 - 0.7 * cloison))
    # rangées de dents sur les côtés du bas
    dent = (S > 0.40) & (S < 0.66) & (sa < -0.30) & (sa > -0.75)
    C = mel(C, mel(np.zeros(A.shape + (3,)) + srgb("#C0A878"), ombre, (np.sin(S * 190) > 0.55) * 1.0), dent * 1.0)
    V = V + np.stack([np.zeros_like(bruit), np.zeros_like(bruit), bruit * 0.0022 + rng.normal(0, 0.0007, S.shape)], -1)

    # pose : museau vers +x, enfoncé, un peu roulé
    tang, roulis, lacet = 0.16, 0.10, 0.0
    ct, st, cr, sr = math.cos(tang), math.sin(tang), math.cos(roulis), math.sin(roulis)
    Mt = np.array(((ct, 0, st), (0, 1, 0), (-st, 0, ct)))
    Mr = np.array(((1, 0, 0), (0, cr, -sr), (0, sr, cr)))
    T = np.array((-0.25, 0.0, 0.047))

    def pose_(P):
        P = np.asarray(P, float) - (0.25, 0, 0)
        return (P @ Mr.T @ Mt.T + (0.25, 0, 0) + T) * k

    # le sable rouge s'est déposé au ras du sol et dans les creux
    haut_ = pose_(V)[..., 2] / k
    C = mel(C, srgb("#B4764C"), np.clip((0.035 - haut_) / 0.035, 0, 1) * np.clip(0.75 + 0.5 * bruit, 0, 1))

    surface(x, pose_(V), np.clip(C, 0, 1), 0, (0.4, 0.4))
    # fonds (nuque et bout du museau)
    for i, inv in ((0, True), (ns - 1, False)):
        cen = V[i].mean(0)
        bague = np.stack([V[i], V[i] * 0.5 + cen * 0.5, np.broadcast_to(cen, V[i].shape)])
        surface(x, pose_(bague), np.stack([C[i], C[i] * 0.8, C[i] * 0.55]), 0, (0.4, 0.4), inverse=not inv)
    # sutures et fêlures : des traits fins posés sur l'os, nets quelle que soit la finesse de la grille
    def sur(si, ai):
        fi, fj = np.clip(si, 0, 1) * (ns - 1), (ai % TAU) / TAU * na
        i, j = min(int(fi), ns - 2), int(fj) % na
        u_, v_ = fi - i, fj - int(fj)
        j1 = (j + 1) % na
        return (V[i, j] * (1 - v_) + V[i, j1] * v_) * (1 - u_) + (V[i + 1, j] * (1 - v_) + V[i + 1, j1] * v_) * u_

    def trait(sa_, c, w, dents=0.0):
        P_ = np.array([sur(a_, b_ + dents * (-1) ** i_ * rng.uniform(0.3, 1.0)) for i_, (a_, b_) in enumerate(sa_)])
        nrm = unit(P_ - np.stack([P_[:, 0], P_[:, 1] * 0, P_[:, 2] * 0], 1))
        P_ = P_ + nrm * 0.0011
        lat = unit(np.cross(np.gradient(P_, axis=0), nrm)) * w
        L_ = []
        for q_, l_ in zip(P_, lat):
            L_ += [q_ - l_, q_ + l_]
        x.ajoute(pose_(L_), [(2 * i_, 2 * i_ + 1, 2 * i_ + 3, 2 * i_ + 2) for i_ in range(len(P_) - 1)], c, 0)

    dessus = math.pi / 2
    brun_ = srgb("#94806A")
    trait([(q, dessus) for q in np.linspace(0.07, 0.64, 40)], brun_, 0.0008, 0.022)            # suture du front et du nez
    for s0, a0_, a1_ in ((0.19, 0.5, 2.64), (0.47, 0.75, 2.39)):
        trait([(s0 + 0.05 * math.cos(q) ** 2 + 0.0035 * (i_ % 2), q) for i_, q in enumerate(np.linspace(a0_, a1_, 30))], brun_, 0.0007)
    for i_ in range(16):                                                                        # fêlures du soleil
        s_, a_ = rng.uniform(0.08, 0.9), rng.uniform(0.15, 2.99)
        P_ = [(s_, a_)]
        for _ in range(int(rng.integers(3, 8))):
            s_, a_ = s_ + rng.uniform(0.008, 0.028), a_ + rng.normal(0, 0.09)
            P_.append((min(s_, 0.99), a_))
        trait(P_, srgb("#78644A") * rng.uniform(0.7, 1.2), 0.0007)
    # les molaires : une rangée de dents carrées de chaque côté
    for cote in (1, -1):
        for j in range(6):
            sj = 0.41 + 0.045 * j
            wj = float(np.interp(sj, prof[:, 0], prof[:, 1]))
            zb = float(np.interp(sj, prof[:, 0], prof[:, 3]))
            o = np.array((sj * 0.5, cote * wj * 0.86, zb * 0.55))
            bas = [o + (dx, cote * dy, 0) for dx, dy in ((-0.010, -0.007), (0.010, -0.007), (0.010, 0.009), (-0.010, 0.009))]
            haut = [q + (rng.normal(0, 0.0015), cote * 0.003, -0.022 - rng.uniform(0, 0.006)) for q in bas]
            x.ajoute(pose_(bas + haut), [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)],
                     mel(srgb("#C8B080"), srgb("#6A5236"), rng.random()), 0)
    # chevilles osseuses et cornes
    corne_c = [srgb("#C0B292"), srgb("#A89676"), srgb("#76624A"), srgb("#342A20")]
    for cote in (1, -1):
        H_ = [(0.052, cote * 0.050, 0.052), (0.043, cote * 0.108, 0.064), (0.035, cote * 0.170, 0.074), (0.040, cote * 0.235, 0.098),
              (0.070, cote * 0.295, 0.132), (0.118, cote * 0.330, 0.175), (0.170, cote * 0.324, 0.222)]
        P = fin(H_, 0.020)
        lg = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        t = lg / lg[-1]
        rr = np.interp(t, (0, 0.14, 0.2, 0.45, 0.75, 1.0), (0.031, 0.029, 0.026, 0.021, 0.013, 0.0006))
        rr = rr * (1 + 0.10 * np.sin(t * 150) * np.exp(-((t - 0.17) / 0.06) ** 2) + 0.03 * np.sin(t * 95) * np.clip(1 - t * 2.2, 0, 1))
        cc = np.stack([np.interp(t, (0.18, 0.4, 0.68, 0.98), [c_[j] for c_ in corne_c]) for j in range(3)], 1)
        cc = cc * (1 + 0.16 * np.sin(t * 70))[:, None]
        cc = mel(cc, os_ * 0.86, np.clip((0.19 - t) * 14, 0, 1))       # la base est encore de l'os
        x.tube(pose_(P), rr * k, 12, cc, 0)
    return x


FABRIQUES = {"genevrier": (genevrier, ["ecorce", "feuille", "mat"]), "genevrier_mort": (genevrier_mort, ["mat"]),
             "josue": (josue, ["mat", "mat", "feuille"]), "yucca": (yucca, ["feuille", "petale", "mat"]),
             "figuier": (figuier, ["mat", "petale"]), "armoise": (armoise, ["mat", "mat", "mat"]),
             "ephedra": (ephedra, ["feuille", "mat"]), "grama": (grama, ["mat"]), "virevoltant": (virevoltant, ["mat"]),
             "fleur_desert": (fleur_desert, ["feuille", "petale"]), "branche_blanche": (branche_blanche, ["mat"]),
             "crane": (crane, ["mat"])}
AVEC_LOIN = {"genevrier", "josue", "yucca", "figuier", "armoise", "ephedra", "grama", "fleur_desert"}
