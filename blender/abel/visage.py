"""Visage d'Abel sculpté sur ses planches (E:/Cities/personnages/Abel/IMAGES), à partir de la tête à topologie d'animation du projet.

1. repères : chaque point de la tête de base (vue orthographique de 1000 px pour 0,36 m) a son point sur la planche 07 ; une
   déformation lisse (noyau biharmonique) amène toute la tête dessus, globes oculaires déplacés sans être déformés ;
2. nez cassé et asymétries ; 3. relief des rides lu sur les planches blanches, en géométrie ;
4. couleur de peau projetée depuis la planche 07 (face, profil) dans les UV de la tête."""
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

IMAGES = Path("E:/Cities/personnages/Abel/IMAGES")
PXB = .00036                                    # base : m par pixel, centre (500, 500) = (0, 1.70)
PXF, UF, VF = .00034, 515.0, 364.0              # planche 07 de face : pixel du milieu des yeux
YEUX_Z = 1.7304

# (base u, v) -> (planche u, v), avance en y (m, négatif = vers l'avant), sorte : "f" lancer de face, "b" bord (sommet le plus proche)
FACE = [
    ((368, 420), (368, 371), 0, "f"), ((458, 431), (459, 374), 0, "f"), ((648, 420), (662, 370), 0, "f"), ((540, 431), (571, 373), 0, "f"),
    ((480, 372), (488, 329), -.003, "f"), ((410, 362), (415, 318), -.004, "f"), ((345, 392), (338, 345), -.003, "f"),
    ((540, 372), (548, 329), -.003, "f"), ((590, 360), (612, 315), -.004, "f"), ((655, 392), (692, 345), -.003, "f"),
    ((500, 400), (516, 352), -.001, "f"), ((500, 455), (519, 405), -.0015, "f"), ((500, 525), (523, 474), .001, "f"),
    ((443, 540), (458, 486), 0, "f"), ((556, 540), (584, 486), 0, "f"), ((500, 569), (521, 505), 0, "f"),
    ((420, 650), (428, 586), -.001, "f"), ((580, 648), (608, 586), -.001, "f"), ((500, 641), (521, 573), -.002, "f"),
    ((500, 690), (521, 610), -.002, "f"), ((500, 745), (525, 700), -.004, "f"),
    ((500, 250), (515, 205), -.005, "f"), ((400, 270), (412, 215), -.003, "f"), ((600, 270), (622, 215), -.003, "f"),
    ((500, 160), (515, 105), -.002, "f"), ((360, 480), (352, 420), -.001, "f"), ((640, 480), (685, 420), -.001, "f"),
    ((370, 590), (352, 520), -.001, "f"), ((630, 590), (684, 520), -.001, "f"),
    ((268, 380), (291, 345), 0, "b"), ((733, 380), (741, 345), 0, "b"), ((318, 670), (311, 640), 0, "b"), ((674, 690), (713, 640), 0, "b"),
    ((218, 450), (228, 425), 0, "b"), ((780, 450), (787, 425), 0, "b"), ((284, 591), (290, 556), 0, "b"), ((712, 595), (736, 556), 0, "b"),
    ((500, 110), (515, 55), 0, "b"), ((340, 830), (330, 800), 0, "b"), ((655, 830), (695, 800), 0, "b"),
]
# profil : (base u, v) du sommet, puis (y, z) voulu relatif aux yeux ; seul y change ici, z vient de la face
FIXES = [(80, 1000), (200, 960), (500, 985), (800, 960), (920, 1000)]

# correspondance (y - y_oeil, z - z_oeil) sculptés -> pixels du profil de la planche 07 (rempli par points sur le maillage)
PXP = .000324


def base_vers_m(u, v):
    return (u - 500) * PXB, 1.70 - (v - 500) * PXB


def planche_vers_m(u, v):
    return (u - UF) * PXF, YEUX_Z - (v - VF) * PXF


def rbf(src, dst):
    """Déformation 3D passant par les points : r + affine."""
    n = len(src)
    K = np.linalg.norm(src[:, None] - src[None], axis=2)
    P = np.hstack([np.ones((n, 1)), src])
    A = np.block([[K + np.eye(n) * 2e-4, P], [P.T, np.zeros((4, 4))]])
    W = np.linalg.solve(A, np.vstack([dst - src, np.zeros((4, 3))]))

    def f(x):
        d = np.zeros_like(x)
        for i in range(0, len(x), 4000):
            y = x[i:i + 4000]
            d[i:i + 4000] = np.linalg.norm(y[:, None] - src[None], axis=2) @ W[:n] + np.hstack([np.ones((len(y), 1)), y]) @ W[n:]
        return x + d
    return f


def sculpte(T):
    """Déforme en place le dictionnaire de tête (tetes_mh.tete, niveau 0) ; rend les globes et les repères utiles."""
    p = np.array(T["head"][0], float)
    faces = [tuple(int(i) for i in f) for f in T["head"][1]]
    bvh = BVHTree.FromPolygons([Vector(q) for q in p], faces)
    src, dst = [], []
    for (bu, bv), (ru, rv), dy, sorte in FACE:
        x, z = base_vers_m(bu, bv)
        if sorte == "f":
            hit = bvh.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)))[0]
            s = np.array(hit)
        else:
            s = p[np.argmin((p[:, 0] - x) ** 2 + (p[:, 2] - z) ** 2)]
        rx, rz = planche_vers_m(ru, rv)
        src.append(s)
        dst.append(np.array((rx, s[1] + dy, rz)))
    for bu, bv in FIXES:
        x, z = base_vers_m(bu, bv)
        for avant in (True, False):
            hit = bvh.ray_cast(Vector((x, -1 if avant else 1, z)), Vector((0, 1 if avant else -1, 0)))[0]
            if hit:
                src.append(np.array(hit))
                dst.append(np.array(hit))
    yeux = {}
    for cle, (pu, pv) in (("eyeRight", (415, 364)), ("eyeLeft", (613, 364))):
        e = np.array(T[cle][0], float)
        c = e.mean(0)
        x, z = planche_vers_m(pu, pv)
        d = np.array((x - c[0], .0015, z - c[2]))
        yeux[cle] = (e, c, d)
        r = np.linalg.norm(e - c, axis=1).max() * .97
        for a in range(8):                              # couronne rigide : les paupières gardent le globe
            for h in (0, .6):
                q = c + r * np.array((math.cos(a * math.pi / 4) * math.cos(h), -math.sin(h) - .15, math.sin(a * math.pi / 4) * math.cos(h)))
                src.append(q)
                dst.append(q + d)
    f = rbf(np.array(src), np.array(dst))
    q = f(p)
    for cle, (e, c, d) in yeux.items():
        T[cle] = (e + d, *T[cle][1:])
    for cle in ("eyelashes", "denture", "bord"):
        if T.get(cle) and len(T[cle][0]):
            T[cle] = (f(np.array(T[cle][0], float)), *T[cle][1:])
    oy = float(np.mean([(c + d)[1] for _, c, d in yeux.values()]))
    q = plisse(profil(nez(q), oy), yeux)
    T["head"] = (q, *T["head"][1:])
    T["eyelashes"] = (plisse(np.array(T["eyelashes"][0], float), yeux), *T["eyelashes"][1:])
    return T


def plisse(q, yeux):
    """Regard un peu plissé : paupière haute abaissée, basse remontée, en glissant sur le globe."""
    for e, c0, d in yeux.values():
        c = c0 + d
        for dz, amp, ray in ((.0062, -.0013, .0165), (-.0060, .0021, .0125)):
            k = cloche(np.hypot((q[:, 0] - c[0]) * .85, q[:, 2] - c[2] - dz), ray) * (q[:, 1] < c[1] + .004)
            q[:, 2] += amp * k
        ext = np.sign(c[0]) * (q[:, 0] - c[0])                              # pli de la paupière haute : il descend sur les cils, surtout au coin externe
        dx = np.clip((ext + .002) / .016, 0, 1)
        k = np.exp(-((q[:, 0] - c[0]) / .0165) ** 2) * np.exp(-((q[:, 2] - c[2] - .0118 + .003 * dx) / .0050) ** 2) * (q[:, 1] < c[1] + .004)
        q[:, 2] -= (.0042 + .0008 * dx) * k
        q[:, 1] -= .0019 * k
    return q


# écart mesuré avec le contour du profil 07 (v de la face, m ; positif = notre surface avançait trop), et demi-largeur touchée
PROFIL = np.array([(296, 0, .040), (332, -.0027, .040), (344, -.0030, .034), (356, -.0006, .020), (368, .0012, .013), (380, .0028, .012), (392, .0039, .012), (404, .0043, .012),
                   (416, .0037, .013), (428, .0028, .014), (440, .0009, .015), (452, -.0010, .016), (464, -.0024, .017), (476, -.0018, .018), (488, -.0007, .018), (500, 0, .018)])


def profil(q, oy):
    """Arête presque droite, bout plein et rond, arcade plus avancée : contour du profil suivi au millimètre."""
    v = (YEUX_Z - q[:, 2]) / PXF + VF
    d, l = np.interp(v, PROFIL[:, 0], PROFIL[:, 1], 0, 0), np.interp(v, PROFIL[:, 0], PROFIL[:, 2])
    x0 = planche_vers_m(520, 400)[0]
    k = np.exp(-((q[:, 0] - x0) / l) ** 2 * 1.1) * (q[:, 1] < oy + .012)
    q[:, 1] += d * k
    # creux sous l'arcade un peu rempli : ombre douce comme sur la face 07
    a = np.abs(q[:, 0] - x0) / PXF
    q[:, 1] -= .0008 * np.exp(-((v - 340) / 9) ** 2) * np.clip((a - 32) / 25, 0, 1) * np.clip((170 - a) / 40, 0, 1) * (q[:, 1] < oy + .02)
    return q


def cloche(d, r):
    return np.clip(1 - d / r, 0, 1) ** 2 * (1 + 2 * np.clip(d / r, 0, 1))


def nez(q):
    """Cassure ancienne : bosse au tiers haut de l'arête, déviation vers sa gauche, bout charnu tombant."""
    x, z = planche_vers_m(517, 398)
    y = q[(abs(q[:, 0] - x) < .004) & (abs(q[:, 2] - z) < .004), 1].min()
    k = cloche(np.linalg.norm((q - (x, y, z)) * (1.25, .8, .8), axis=1), .017)
    q[:, 1] -= .0030 * k
    q[:, 0] += .0020 * k
    x, z = planche_vers_m(523, 440)
    k = cloche(np.linalg.norm((q - (x, y - .010, z)) * (1.2, .8, .8), axis=1), .016)
    q[:, 0] -= .0014 * k
    q[:, 1] += .0012 * k
    x, z = planche_vers_m(523, 482)
    y = q[(abs(q[:, 0] - x) < .004) & (abs(q[:, 2] - z) < .004), 1].min()
    k = cloche(np.linalg.norm(q - (x, y + .006, z), axis=1), .018)
    q[:, 2] -= .0010 * k
    return affine_nez(q)


def affine_nez(q):
    """Largeur mesurée sur la face 07 : ailes 122 px, contre 133 avant ; bout plus étroit, joues intactes."""
    x0 = planche_vers_m(520, 400)[0]
    u, v = (q[:, 0] - x0) / PXF, (YEUX_Z - q[:, 2]) / PXF + VF
    f = np.interp(v, (395, 430, 455, 495, 512, 530), (0, .10, .13, .12, .07, 0))
    k = 1 - np.clip((np.abs(u) - 62) / 45, 0, 1)
    q[:, 0] -= (q[:, 0] - x0) * f * k * k * (3 - 2 * k) * (q[:, 1] < .02)
    for s in (-1, 1):                                                       # bord des narines relevé : elles s'ouvrent de face
        k = np.exp(-((u - s * 31) / 13) ** 2 - ((v - 489) / 9) ** 2) * (q[:, 1] < .02)
        q[:, 2] += .0024 * k
        k = np.exp(-((u - s * 54) / 13) ** 2 - ((v - 491) / 11) ** 2) * (q[:, 1] < .02)            # aile ronde, un peu plus basse
        q[:, 2] -= .0019 * k
        q[:, 0] += s * .0012 * k
    return q


# ------------------------------------------------------------------ images
def lit(nom):
    im = bpy.data.images.load(str(IMAGES / nom), check_existing=True)
    l, h = im.size
    a = np.empty(l * h * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(h, l, 4)[::-1, :, :3]                 # ligne 0 en haut


def tuile(px, x, y, cote=508):
    return px[y:y + cote, x:x + cote]


def echantillonne(t, u, v):
    """Bilinéaire ; u, v dans le repère 1000 px de la tuile."""
    h, l = t.shape[:2]
    x = np.clip(u * l / 1000 - .5, 0, l - 1.001)
    y = np.clip(v * h / 1000 - .5, 0, h - 1.001)
    i, j = x.astype(int), y.astype(int)
    a, b = (x - i)[:, None], (y - j)[:, None]
    g = t if t.ndim == 3 else t[..., None]
    return (g[j, i] * (1 - a) + g[j, i + 1] * a) * (1 - b) + (g[j + 1, i] * (1 - a) + g[j + 1, i + 1] * a) * b


def flou(a, r):
    """Trois passages de moyenne glissante, proche d'un flou gaussien."""
    for _ in range(3):
        for axe in (0, 1):
            c = np.cumsum(np.concatenate([np.repeat(np.take(a, [0], axe), r + 1, axe), a, np.repeat(np.take(a, [-1], axe), r, axe)], axe), axe, dtype=np.float64)
            n = a.shape[axe]
            a = ((np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axe) - np.take(c, np.arange(0, n), axe)) / (2 * r + 1)).astype(np.float32)
    return a


# profil gauche de la planche 07 : (y, z) relatifs au bout du nez et aux yeux se lisent sur des repères du maillage sculpté
def cale_profil(q, oeil_y):
    """Pixels (u, v) du profil 07 pour des points (y, z) : transformation par morceaux calée sur repères."""
    milieu = q[np.abs(q[:, 0] - .002) < .006]

    def avant(z):
        k = milieu[np.abs(milieu[:, 2] - z) < .0025]
        return k[:, 1].min()
    zf = lambda v: YEUX_Z - (v - VF) * PXF
    oreille = q[(q[:, 0] > .076) & (q[:, 2] > zf(560)) & (q[:, 2] < zf(350))]
    haut, bas = oreille[oreille[:, 2].argmax()], oreille[oreille[:, 2].argmin()]
    arr = oreille[oreille[:, 1].argmax()]
    pts = [(avant(zf(205)), zf(205), 250, 212), (avant(zf(318)), zf(318), 217, 318), (avant(zf(352)), zf(352), 238, 352), (avant(zf(405)), zf(405), 197, 408),
           (avant(zf(478)), zf(478), 146, 484), (avant(zf(505)), zf(505), 205, 526), (avant(zf(573)), zf(573), 208, 586), (avant(zf(610)), zf(610), 212, 618),
           (avant(zf(700)), zf(700), 200, 712), (oeil_y - .010, YEUX_Z, 280, 366), (haut[1], haut[2], 610, 362), (bas[1], bas[2], 565, 554), (arr[1], arr[2], 668, 420),
           (q[:, 1].max(), 1.75, 885, 330), (avant(zf(850)), zf(850), 405, 850)]
    s = np.array([(a, b) for a, b, _, _ in pts])
    d = np.array([(c, e) for *_, c, e in pts], float)
    K = np.linalg.norm(s[:, None] - s[None], axis=2)
    P = np.hstack([np.ones((len(s), 1)), s])
    W = np.linalg.solve(np.block([[K + np.eye(len(s)) * 1e-3, P], [P.T, np.zeros((3, 3))]]), np.vstack([d, np.zeros((3, 2))]))

    def f(y, z):
        x = np.stack([y, z], 1)
        r = np.empty((len(x), 2))
        for i in range(0, len(x), 200000):
            b = x[i:i + 200000]
            r[i:i + 200000] = np.linalg.norm(b[:, None] - s[None], axis=2) @ W[:len(s)] + np.hstack([np.ones((len(b), 1)), b]) @ W[len(s):]
        return r[:, 0], r[:, 1]
    return f


def poids_vues(N, P, oeil_y):
    """Part de la vue de face et des profils selon l'orientation de la surface."""
    f = np.clip((-N[:, 1] - .30) / .40, 0, 1)
    f = f * f * (3 - 2 * f)
    f *= 1 - np.clip((P[:, 1] - oeil_y - .045) / .02, 0, 1)
    return f


def relief(q, N, oeil_y, z_dec=0.0):
    """Hauteur des rides en mètres (négatif = sillon) lue sur les planches blanches 08, par sommet."""
    F, G = lit("09_TETE_NUE_HD.png").mean(2), tuile(lit("08_BLANC_VISAGE_YEUX.png"), 514, 2).mean(2)

    def hauteur(t):
        return np.clip(flou(t, 1) - flou(t, 7), -.14, .10)
    z = q[:, 2] - z_dec
    u, v = q[:, 0] / PXF + UF, (YEUX_Z - z) / PXF + VF
    # tête nue 09, calée sur la face 07 par les yeux, le nez et la bouche ; plis fins et bourrelets
    H = 1.6 * np.clip(flou(F, 1) - flou(F, 9), -.20, .10) + 1.0 * np.clip(flou(F, 4) - flou(F, 24), -.16, .12)
    H7 = lit("07_COULEUR_VISAGE.png")
    H7 = tuile(H7, 2, 2).mean(2)
    H7 = 1.5 * np.clip(flou(H7, 1) - flou(H7, 5), -.12, .08)             # rides de la photo elle-même : pile sous la couleur, jamais en double
    hf = .80 * echantillonne(H7, u, v)[:, 0] + .35 * echantillonne(H, (521.5 + (u - 514) / .83) * 1000 / 1024, (370 + (v - 364) / .83) * 1000 / 1024)[:, 0]
    pu, pv = cale_profil(np.column_stack([q[:, 0], q[:, 1], z]), oeil_y)(q[:, 1], z)
    hp = echantillonne(hauteur(G), pu, pv)[:, 0]
    w = poids_vues(N, q, oeil_y)
    cote = np.clip((np.abs(N[:, 0]) - .35) / .3, 0, 1)
    bas = np.clip((500 - v) / 25, 0, 1)
    menton = np.clip((735 - v) / 40, 0, 1) * np.clip((np.hypot((u - 521) / 100, (v - 578) / 30) - .9) / .4, 0, 1)      # la tête nue 09 n'a pas de barbe : plis des joues gardés
    h = hf * w * np.maximum(bas, menton) + hp * (1 - w) * cote * bas
    # peau seulement : ni cheveux, ni barbe, ni sourcils, ni bord des yeux, ni oreilles
    peau = np.clip((v - 165) / 30, 0, 1) * np.clip((735 - v) / 25, 0, 1)
    cou = np.clip((v - 760) / 20, 0, 1) * np.clip((960 - v) / 40, 0, 1) * (N[:, 1] < -.2)
    peau = np.maximum(peau, cou * .8)
    peau *= 1 - np.clip((np.abs(q[:, 0]) - .060) / .008, 0, 1)
    for eu in (415, 613):
        peau *= np.clip((np.hypot((u - eu) / 62, (v - 366) / 21) - .85) / .35, 0, 1)
        peau *= np.clip((np.hypot((u - eu) / 90, (v - 326) / 24) - .8) / .4, 0, 1)
    peau *= np.clip((np.hypot((u - 521) / 75, (v - 500) / 22) - .85) / .3, 0, 1)
    peau *= 1 - .60 * np.clip(1.6 - np.hypot((u - 521) / 62, (v - 440) / 70), 0, 1)          # nez : pores et taches, pas des bosses
    peau *= 1 - .40 * np.clip((np.abs(u - 520) - 125) / 25, 0, 1) * (v < 480)                          # patte d'oie plus douce
    peau *= 1 - .75 * np.clip(1.7 - np.hypot((np.abs(u - 520) - 78) / 34, (v - 478) / 48), 0, 1)        # sillon à l'aile du nez : déjà dans la photo
    peau *= 1 - .85 * np.clip(1.6 - np.hypot((u - 519) / 38, (v - 340) / 24), 0, 1)                     # racine du nez : pas de marche
    peau *= 1 - .40 * np.clip((v - 440) / 40, 0, 1)
    return .0021 * np.tanh(h * peau * .0135 / .0021)                                       # pas de crevasse aux ailes du nez


def eclaire(t, yeux, r):
    """Retire l'ombre de la photo : forte dans les orbites, légère ailleurs (le volume refait la sienne)."""
    h, l = t.shape[:2]
    y, x = np.mgrid[0:h, 0:l]
    x, y = (x + .5) * 1000 / l, (y + .5) * 1000 / h
    L = flou(t.mean(2), 14)
    joue = np.median(t.mean(2)[int(.43 * h):int(.47 * h), int((yeux[0][0] - 25) * l / 1000):int((yeux[0][0] + 45) * l / 1000)])
    m = np.zeros((h, l))
    for a, b in yeux:
        m = np.maximum(m, np.clip(1.5 - np.hypot((x - a) / r[0], (y - b) / r[1]), 0, 1))
    peau = np.clip((y - 200) / 40, 0, 1) * np.clip((500 - y) / 40, 0, 1)
    m = m * (1 - .55 * np.clip((356 - y) / 14, 0, 1))                          # au-dessus de la paupière, l'ombre de la planche reste
    if len(yeux) == 2:                                                      # ailes du nez : leur ombre est aussi dans la photo
        for a in (462, 577):
            m = np.maximum(m, .9 * np.clip(1.5 - np.hypot((x - a) / 26, (y - 472) / 34), 0, 1))
    g = np.clip(joue / np.maximum(L, .05), .85, 2.4) ** ((1.0 * m + .45 * (1 - m)) * peau)
    r_ = t * g[..., None]
    pj = t[int(.42 * h):int(.46 * h), int((yeux[0][0] - 25) * l / 1000):int((yeux[0][0] + 45) * l / 1000)].reshape(-1, 3)
    teint = np.median(pj, 0) / np.median(pj, 0).mean()                       # une ombre éclaircie garde un rouge trop fort : retour au teint de la joue
    teint = 1 + (teint - 1) * (1 - .12 * m[..., None])
    k = np.clip((g - 1.03) / .4, 0, .95)[..., None]
    r_ = r_ * (1 - k) + r_.mean(2, keepdims=True) * teint * k
    return np.clip(r_, 0, 1).astype(np.float32)


def couleur(P, N, oeil_y, z_dec=0.0):
    """Couleur sRGB projetée par point (P dans le repère du corps), et masque poil (0 peau, 1 poil)."""
    px = lit("07_COULEUR_VISAGE.png")
    F, G = eclaire(tuile(px, 2, 2), ((415, 358), (613, 358)), (105, 58)), eclaire(tuile(px, 1026, 2), ((285, 362),), (85, 60))
    z = P[:, 2] - z_dec
    u, v = P[:, 0] / PXF + UF, (YEUX_Z - z) / PXF + VF
    q = np.column_stack([P[:, 0], P[:, 1], z])
    cf = echantillonne(F, u, v)
    pu, pv = cale_profil(q[::max(1, len(q) // 60000)], oeil_y)(P[:, 1], z)
    cp = echantillonne(G, pu, pv)
    w = poids_vues(N, P, oeil_y)[:, None]
    # raccord de ton entre les deux vues, mesuré sur la joue
    joue = (w[:, 0] > .3) & (w[:, 0] < .7) & (v > 390) & (v < 480)
    if joue.sum() > 50:
        cp = cp * np.clip(np.median(cf[joue], 0) / np.median(cp[joue], 0), .8, 1.25)
    return np.clip(cf * w + cp * (1 - w), 0, 1), u, v, pu, pv, w[:, 0]
