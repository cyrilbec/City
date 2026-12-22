"""Visage animable des têtes MetaHuman de la foule : poids sur les os de visage Rocketbox, dents, bord humide de l'œil, et poses d'essai.

Toutes les têtes ont les mêmes sommets et le même dépliage : les poids de la bouche, des joues et des sourcils sont des fonctions des UV, calculées une fois ;
ceux des paupières viennent de la forme de chaque tête (angle autour du globe), pour que la même rotation de l'os ferme exactement chaque œil.
Le jeu bouge ces os dans le greffon `VCVisage` ; `pose` fait ici les mêmes calculs (constantes communes : PAUPIERE_H, PAUPIERE_B, RECUL) pour les contrôles.

Repère : x vers la gauche du personnage (os L), -y vers l'avant, z vers le haut.
"""
import math

import numpy as np

PAUPIERE_H, PAUPIERE_B = 42., 14.          # degrés autour du centre de l'œil, paupière du haut vers le bas, paupière du bas vers le haut, œil fermé
RECUL = .0077                              # m : le centre du globe MetaHuman est derrière l'os Rocketbox de l'œil (voir tetes_mh.greffe)
AVANCE = .0007                             # m : la paupière avance en se fermant (la moyenne linéaire des poids la rapprocherait du globe)
BOUCHE_U, BOUCHE_V, BOUCHE_R = .5, .4141, .078          # fente de la bouche dans les UV : milieu, hauteur, demi-largeur
OEIL_V = .6194                             # ligne de l'œil dans les UV
OS = ("MJaw", "MBottomLip", "LMouthBottom", "RMouthBottom", "MUpperLip", "LUpperlip", "RUpperlip", "LMouthCorner", "RMouthCorner", "LCaninus", "RCaninus",
      "LCheek", "RCheek", "LInnerEyebrow", "RInnerEyebrow", "MMiddleEyebrow", "LOuterEyebrow", "ROuterEyebrow",
      "LEyeBlinkTop", "REyeBlinkTop", "LEyeBlinkBottom", "REyeBlinkBottom")
MACHOIRE = ("MBottomLip", "LMouthBottom", "RMouthBottom")                      # os portés par la mâchoire dans le squelette
COMMUN = {}                                # poids tirés des UV, mêmes pour toutes les têtes


def lisse(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def ilots(f, uv):
    """Numéro d'îlot UV de chaque face."""
    cle = np.c_[f.ravel(), np.round(uv.reshape(-1, 2) * 1e4).astype(np.int64)]
    _, ids = np.unique(cle, axis=0, return_inverse=True)
    ids = ids.reshape(-1, 3)
    par = np.arange(ids.max() + 1)
    while True:
        m, q = par[ids].min(1), par.copy()
        for k in range(3):
            np.minimum.at(q, ids[:, k], m)
        q = q[q]
        if (q == par).all():
            return par[ids[:, 0]]
        par = q


def voisins(n, f):
    """Voisins de chaque sommet, en tableau (n, degré max) complété par le sommet lui-même, et degrés."""
    a = np.unique(np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1), axis=0)
    a = np.concatenate([a, a[:, ::-1]])
    a = a[np.argsort(a[:, 0], kind="stable")]
    d = np.bincount(a[:, 0], minlength=n)
    V, rang = np.repeat(np.arange(n)[:, None], d.max(), 1), np.arange(len(a)) - np.r_[0, np.cumsum(d)][a[:, 0]]
    V[a[:, 0], rang] = a[:, 1]
    return V, d


def adoucit(W, V, d, libre, tours):
    """Moyenne des voisins, `tours` fois, sur les sommets `libre` seulement."""
    i = np.where(libre)[0]
    Vi, di = V[i], np.maximum(d[i], 1)[:, None]
    plein = np.arange(V.shape[1])[None] < di
    for _ in range(tours):
        W[i] = .3 * W[i] + .7 * (W[Vi] * plein[..., None]).sum(1) / di
    return W


def _base(f, uv, n):
    """Éléments communs aux têtes : UV de la grande nappe, sommets cachés (sac de la bouche, dedans des paupières), voisinage, poids hors paupières."""
    if n in COMMUN:
        return COMMUN[n]
    isl = ilots(f, uv)
    g = isl == np.bincount(isl).argmax()
    U = np.full((n, 2), np.nan)
    U[f[g].ravel()] = uv[g].reshape(-1, 2)
    dedans = np.isnan(U[:, 0])
    sac = np.zeros(n, bool)
    sac[f[~g & (np.bincount(isl)[isl] > 150)].ravel()] = True
    V, d = voisins(n, f)
    u, v = np.nan_to_num(U[:, 0] - BOUCHE_U, nan=9.), np.nan_to_num(U[:, 1], nan=9.)
    s = abs(u)
    W = {k: np.zeros(n) for k in OS}
    # mâchoire : champ de déplacement d'une fente elliptique (0 lèvre du haut, 1 lèvre du bas, 1/2 au coin), éteint vers les pommettes, l'oreille et le cou
    z = u / BOUCHE_R + 1j * (v - BOUCHE_V) / BOUCHE_R
    r = np.sqrt(z * z - 1 + 0j)
    r = np.where(np.sign(r.imag) == np.sign(z.imag), r, -r)
    fente = np.where(dedans, 0, (r - z).imag)
    joue = lisse((.50 - v) / .17)
    J = np.clip(joue - .5 * fente, 0, 1) * lisse((v - .228) / .062) * lisse((.30 - s) / .14)
    bas = v < BOUCHE_V
    dv = abs(v - BOUCHE_V)
    haut = lambda c: 1 - lisse((dv - .036) / .03)                       # plein sur la lèvre, nul au menton ou sous le nez
    pic = lambda c, larg: lisse(1 - abs(u - c) / larg)
    rond = lambda cu, cv, ru, rv: lisse(1 - np.hypot((u - cu) / ru, (v - cv) / rv))
    for k, amp in (("MBottomLip", .8), ("MUpperLip", .8)):
        W[k] = amp * pic(0, .046) * haut(0) * (bas if "Bottom" in k else ~bas)
    for c, sg in (("L", 1), ("R", -1)):
        W[c + "MouthBottom"] = .62 * pic(sg * .040, .040) * haut(0) * bas
        W[c + "Upperlip"] = .68 * pic(sg * .040, .040) * haut(0) * ~bas
        e = np.where(u * sg > BOUCHE_R, .082, .046)
        W[c + "MouthCorner"] = .72 * lisse(1.12 - np.hypot((u * sg - BOUCHE_R) / e, (v - BOUCHE_V) / .062))
        W[c + "Caninus"] = .37 * rond(sg * .078, .478, .055, .058)
        W[c + "Cheek"] = .5 * rond(sg * .128, .548, .082, .056)
        W[c + "InnerEyebrow"] = .8 * rond(sg * .082, .684, .07, .058)
        W[c + "OuterEyebrow"] = .85 * rond(sg * .165, .684, .075, .058)
    W["MMiddleEyebrow"] = .7 * rond(0, .682, .062, .062)
    F = np.stack([np.where(dedans, 0, W[k]) for k in OS], 1)
    F[:, 0] = np.where(dedans, 0, J)
    # le sac de la bouche et le dedans des paupières prolongent les bords
    F = adoucit(F, V, d, dedans, 400)
    levres = ~dedans & (abs(v - BOUCHE_V) < .012) & (s < BOUCHE_R + .004)
    F = adoucit(F, V, d, ~dedans & ~levres, 3)
    COMMUN[n] = {"U": U, "dedans": dedans, "V": V, "d": d, "F": F, "sac": sac, "ilots": isl, "f": f}
    return COMMUN[n]


def centres(T):
    """Centre des deux globes : {"L": point, "R": point} (celui du côté des x positifs est l'œil gauche)."""
    c = {}
    for k in ("eyeLeft", "eyeRight"):
        q = T[k][0]
        m = (q.min(0) + q.max(0)) / 2
        r = np.ptp(q[:, 0]) / 2
        c["L" if m[0] > 0 else "R"] = np.array([m[0], q[:, 1].max() - r, m[2]])
    return c


def paupieres(p, U, dedans, C):
    """Poids des quatre paupières, d'après l'angle de chaque point autour du globe : la rotation de l'os (PAUPIERE_H, PAUPIERE_B) amène les deux bords
    sur une même ligne, au quart bas de l'ouverture."""
    P = {}
    u, v = np.nan_to_num(U[:, 0] - .5, nan=9.), np.nan_to_num(U[:, 1], nan=9.)
    for c, sg in (("L", 1), ("R", -1)):
        q = p - C[c]
        x, an = q[:, 0] * sg, np.degrees(np.arctan2(q[:, 2], -q[:, 1]))
        us = u * sg
        zone = (us > .058) & (us < .19) & (v > .585) & (v < .678) & (q[:, 1] < .004)
        bord = lambda v0: zone & (abs(v - v0) < .0005) & (us > .0862) & (us < .156)
        L = []
        for v0 in (.6206, .6182):
            i = np.where(bord(v0))[0]
            i = i[np.argsort(x[i])]
            L.append((x[i], an[i]))
        (xh, ah), (xb, ab) = L
        th, tb = np.interp(x, xh, ah), np.interp(x, xb, ab)
        ferme = tb + .25 * (th - tb)
        cote = lisse((x - xh[0] + .0060) / .0085) * lisse((xh[-1] + .0035 - x) / .0035)          # s'éteint aux deux coins
        ph = np.clip((th - ferme) / PAUPIERE_H, 0, 1) * cote * (1 - lisse((an - th - 11) / 19)) * (1 - lisse((v - .640) / .030))
        pb = np.clip((ferme - tb) / PAUPIERE_B, 0, 1) * cote * (1 - lisse((tb - an - 5) / 22))
        P[c + "EyeBlinkTop"] = np.where(zone & (v > OEIL_V), ph, 0)
        P[c + "EyeBlinkBottom"] = np.where(zone & (v <= OEIL_V), pb, 0)
    return P


def masque(T):
    """Part de chaque os de visage (colonnes OS) pour les sommets de T["head"] ; le reste va à la tête. Quatre os au plus par sommet, tête comprise."""
    p, f, uv, _ = T["head"]
    B = _base(f, uv, len(p))
    F = B["F"].copy()
    P = paupieres(p, B["U"], B["dedans"], centres(T))
    k = [OS.index(o) for o in P]
    F[:, k] = np.stack(list(P.values()), 1)
    q = adoucit(F[:, k].copy(), B["V"], B["d"], B["dedans"] & ~B["sac"], 200)
    v = np.nan_to_num(B["U"][:, 1], nan=9.)
    F[:, k] = adoucit(q, B["V"], B["d"], ~B["dedans"] & (abs(v - OEIL_V) > .0036), 3)
    # partage : le coin de la bouche prend autant à la mâchoire qu'à la tête ; les lèvres ne dépassent pas la part qui les porte
    J = F[:, 0].copy()
    coin = F[:, [OS.index("LMouthCorner"), OS.index("RMouthCorner")]].sum(1)
    Jr, Hr = J * (1 - coin), (1 - J) * (1 - coin)
    bas = [OS.index(o) for o in MACHOIRE]
    haut = [i for i, o in enumerate(OS) if o not in MACHOIRE and o != "MJaw" and "MouthCorner" not in o]
    for L, dispo in ((bas, Jr), (haut, Hr)):
        t = F[:, L].sum(1)
        F[:, L] *= np.minimum(1, dispo * .97 / np.maximum(t, 1e-9))[:, None]
    F[:, 0] = Jr - F[:, bas].sum(1)
    F[F < .012] = 0
    tout = np.c_[F, np.clip(1 - F.sum(1), 0, 1)]
    o = np.argsort(-tout, 1)
    np.put_along_axis(tout, o[:, 4:], 0, 1)
    tout /= tout.sum(1, keepdims=True)
    return tout[:, :-1]


def applique(F, W, pre):
    """Partage la part « Head » des poids `W` (liste de dictionnaires, un par sommet) entre les os de visage."""
    for w, x in zip(W, F):
        h = w.get(pre + "Head", 0)
        if h <= 0 or not x.any():
            continue
        for i in np.where(x > 0)[0]:
            w[pre + OS[i]] = w.get(pre + OS[i], 0) + h * float(x[i])
        w[pre + "Head"] = h * float(1 - x.sum())
    return W


def suit_bord(q, f, T, F, pre):
    """Poids des cils et du bord humide : chaque morceau, rigide, suit les points de paupière les plus proches de sa racine."""
    p = T["head"][0]
    B = _base(T["head"][1], T["head"][2], len(p))
    U = B["U"]
    u, v = np.nan_to_num(abs(U[:, 0] - .5), nan=9.), np.nan_to_num(U[:, 1], nan=9.)
    b = np.where((u > .066) & (u < .176) & (abs(v - OEIL_V) < .0042))[0]
    C = centres(T)
    par = np.arange(len(q))
    while True:
        m, r = par[f].min(1), par.copy()
        for k in range(3):
            np.minimum.at(r, f[:, k], m)
        if (r == par).all():
            break
        par = r
    res = [None] * len(q)
    for c in np.unique(par):
        i = np.where(par == c)[0]
        e = C["L" if q[i, 0].mean() > 0 else "R"]
        rac = q[i[np.argsort(np.linalg.norm(q[i] - e, axis=1))[:max(1, len(i) // 3)]]].mean(0)
        d = np.linalg.norm(p[b] - rac, axis=1)
        k = np.argsort(d)[:4]
        w = 1 / (d[k] + 3e-4)
        x = (F[b[k]] * w[:, None]).sum(0) / w.sum()
        haut = x[OS.index("LEyeBlinkTop")] + x[OS.index("REyeBlinkTop")] >= x[OS.index("LEyeBlinkBottom")] + x[OS.index("REyeBlinkBottom")]
        for j, o in enumerate(OS):                                      # une racine entre les deux paupières n'en suit qu'une
            if "Blink" in o and ("Top" in o) != haut:
                x[j] = 0
        W = {pre + OS[j]: float(x[j]) for j in np.where(x > .01)[0]}
        W[pre + "Head"] = 1 - sum(W.values())
        for j in i:
            res[j] = W
    return res


# ------------------------------------------------------------------ dents, langue, bord humide : posés sur les coins inutiles de la texture de l'œil
COIN = .06                                 # côté des quatre pastilles, dans les UV de l'œil (le fond du globe, jamais vu)


def pastilles(px):
    """Peint les coins de la texture de l'œil (h, l, 3), valeurs sRGB : denture en bas à gauche (haut : gencive ; droite : fond de la bouche), langue en bas à
    droite, bord humide en haut à gauche, noir de bouche en haut à droite."""
    n = px.shape[0]
    k = int(n * COIN * 1.3)
    v, u = (np.mgrid[0:k, 0:k] + .5) / k * 1.3
    t = lisse((v - .52) / .12)[..., None]
    dent = np.array((.86, .82, .74)) * (1 - t) + np.array((.52, .27, .26)) * t
    px[:k, :k] = dent * (1 - .72 * np.clip(u, 0, 1) ** .8)[..., None]
    px[:k, n - k:] = np.array((.50, .25, .24)) * (1 - .6 * np.clip(u[:, ::-1], 0, 1))[..., None]
    px[n - k:, :k] = np.array((.60, .40, .37))
    px[n - k:, n - k:] = np.array((.10, .04, .035))
    return px


def denture(b, morceau):
    """Dents et langue (niveau 3, 700 triangles) : (points, faces, UV sur les pastilles, vrai si le sommet suit la mâchoire)."""
    p, f, uv, _, _ = morceau(b, {"teeth": "d"})
    if not len(f):
        return None
    isl = ilots(f, uv)
    m = uv.mean(1)
    av = p[:, 1].min()
    haut = np.isin(isl, np.unique(isl[(m[:, 1] > .81) & (m[:, 0] < .87)]))
    bas = np.isin(isl, np.unique(isl[(m[:, 1] > .63) & (m[:, 1] < .79) & (m[:, 0] < .87)])) & ~haut
    langue = ~haut & ~bas & (p[f][:, :, 1].max(1) < av + .046) & (m[:, 1] < .7)
    fond = p[f][:, :, 1].min(1) > av + .042
    P, F, UV, J, n = [], [], [], [], 0
    for g, genre in ((haut & ~fond, "h"), (bas & ~fond, "b"), (langue, "l")):
        if not g.any():
            continue
        s, inv = np.unique(f[g], return_inverse=True)
        q = p[s]
        prof = np.clip((q[:, 1] - av) / .040, 0, 1)
        if genre == "l":
            c = np.c_[1 - COIN * (1 - prof) * .9 - .002, np.full(len(q), COIN * .5)]
        else:
            t = (q[:, 2] - q[:, 2].min()) if genre == "h" else (q[:, 2].max() - q[:, 2])
            c = np.c_[COIN * (.04 + .92 * prof), COIN * np.clip(.05 + t / .019, .05, .96)]
        P.append(q); F.append(inv.reshape(-1, 3) + n); UV.append(c); J.append(np.full(len(q), genre != "h"))
        n += len(q)
    P, F, UV = np.concatenate(P), np.concatenate(F), np.concatenate(UV)
    return P, F, UV[F], np.concatenate(J)


def bord_humide(b, morceau):
    """Liseré humide et coin rose de l'œil (238 triangles) : (points, faces, UV, rien)."""
    p, f, _, _, _ = morceau(b, {"eyeEdge": "e"})
    if not len(f):
        return None
    c = np.tile(np.array((COIN * .5, 1 - COIN * .5)), (len(f), 3, 1))
    return p, f, c, None


def assombrit(px, T):
    """Fond de la bouche dans la peau peinte (h, l, 3) : rouge presque noir, sans toucher aux lèvres."""
    p, f, uv, _ = T["head"]
    B = _base(f, uv, len(p))
    n = px.shape[0]
    masq = np.zeros((n, n), np.float32)
    isl = B["ilots"]
    g = (isl != np.bincount(isl).argmax()) & (np.bincount(isl)[isl] > 150)
    av = p[np.unique(f[g])][:, 1].min()
    for t, q in zip(uv[g], p[f[g]]):
        a = t * n
        x0, y0 = np.floor(a.min(0)).astype(int) - 1
        x1, y1 = np.ceil(a.max(0)).astype(int) + 2
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, n), min(y1, n)
        Y, X = np.mgrid[y0:y1, x0:x1] + .5
        (ax, ay), (bx, by), (cx, cy) = a
        D = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(D) < 1e-9:
            continue
        l0, l1 = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / D, ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / D
        ok = (l0 > -.15) & (l1 > -.15) & (l0 + l1 < 1.15)
        prof = l0 * q[0, 1] + l1 * q[1, 1] + (1 - l0 - l1) * q[2, 1] - av
        z = masq[y0:y1, x0:x1]
        z[ok] = np.maximum(z[ok], (.25 + .67 * lisse((prof - .001) / .010))[ok])
    m = masq[..., None]
    return px * (1 - m) + np.array((.13, .05, .045), np.float32) * m


# ------------------------------------------------------------------ poses (contrôle dans Blender ; mêmes formules dans VCVisage.cpp)
def _rot(axe, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]]) if axe == "x" else np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def pose(R, clin=(0, 0), regard=(0, 0), machoire=0., bas=(0, 0), haut=(0, 0), coinL=(0, 0, 0), coinR=(0, 0, 0), joue=0., plisse=0., sourcil=0., sourcil_ext=0., mh=True, **_):
    """Transformations (rotation, translation) à appliquer à la pose de repos, par os. `R` : position de repos des os (m).
    clin : fermeture des yeux L, R (0 à 1). regard : lacet (+ vers la gauche du personnage), tangage (+ haut), degrés. machoire : degrés.
    plisse : yeux plissés (0 à 1), surtout la paupière du bas. bas, haut : lèvres (avant, haut) en cm. coin : (dehors, haut, avant) en cm. joue, sourcils : cm vers le haut."""
    D = {}
    tr = lambda x, y, z: np.array([x, y, z]) * .01
    autour = lambda M, c: (M, c - M @ c)
    ajoute = lambda A, t: (A[0], A[1] + t)
    I = np.eye(3)
    for c, sg, k in (("L", 1, 0), ("R", -1, 1)):
        e = R[c + "Eye"] + (np.array([0, RECUL, 0]) if mh else 0)
        G = _rot("z", regard[0]) @ _rot("x", -regard[1])
        D[c + "Eye"] = autour(G, e)
        b = clin[k]
        suit = -regard[1] * (.62 if regard[1] < 0 else .5) * (1 - b)                 # la paupière accompagne le regard
        D[c + "EyeBlinkTop"] = ajoute(autour(_rot("x", PAUPIERE_H * min(1, b + .1 * plisse) + suit), e), np.array([0, -AVANCE * math.sin(math.pi * min(b, .5)), 0]))
        D[c + "EyeBlinkBottom"] = autour(_rot("x", -PAUPIERE_B * min(1, b + .55 * plisse) + suit * .55), e)
    J = autour(_rot("x", machoire), R["MJaw"])
    D["MJaw"] = J
    demi = autour(_rot("x", machoire * .5), R["MJaw"])
    D["MBottomLip"] = ajoute(J, tr(0, -bas[0], bas[1]))
    D["MUpperLip"] = (I, tr(0, -haut[0], haut[1]))
    for c, sg, q in (("L", 1, coinL), ("R", -1, coinR)):
        q = (q[0], q[1] if q[1] < .6 else .6 + .5 * (1 - math.exp((.6 - q[1]) / .5)), q[2])        # un coin trop haut fait une grimace
        D[c + "MouthCorner"] = ajoute(demi, tr(sg * q[0], -q[2], q[1]))
        D[c + "MouthBottom"] = ajoute(J, tr(sg * q[0] * .45, -(bas[0] * .7 + q[2] * .35), bas[1] * .78 + q[1] * .3))
        D[c + "Upperlip"] = (I, tr(sg * q[0] * .45, -(haut[0] * .7 + q[2] * .35), haut[1] * .8 + q[1] * .3))
        D[c + "Caninus"] = (I, tr(sg * q[0] * .35, 0, q[1] * .55))
        D[c + "Cheek"] = (I, tr(sg * joue * .35, -joue * .15, joue))
        D[c + "InnerEyebrow"] = (I, tr(0, 0, sourcil))
        D[c + "OuterEyebrow"] = (I, tr(0, 0, sourcil_ext))
    D["MMiddleEyebrow"] = (I, tr(0, 0, sourcil))
    return D


POSES = {
    "neutre": {},
    "ferme": dict(clin=(1, 1)),
    "cote": dict(regard=(26, -6)),
    "a": dict(machoire=9.5, bas=(0, .05), haut=(.05, .2), coinL=(-.05, 0, 0), coinR=(-.05, 0, 0), sourcil=.1),
    "o": dict(machoire=6.5, bas=(.45, -.05), haut=(.4, .1), coinL=(-.65, .05, .55), coinR=(-.65, .05, .55)),
    "sourire": dict(coinL=(.7, 1.0, -.35), coinR=(.7, 1.0, -.35), joue=.6, plisse=.6, haut=(-.05, .12), bas=(-.05, .06), sourcil=.04),
    "rire": dict(coinL=(.85, 1.15, -.35), coinR=(.85, 1.15, -.35), joue=.8, plisse=1., haut=(-.05, .4), bas=(0, .05), machoire=5., clin=(.15, .15), sourcil=.15),
    "bas": dict(regard=(4, -24)),
    "haut": dict(regard=(-10, 16), sourcil=.25),
}
