"""Les gares de la voie de montagne : un modèle de base (quai, abri, château d'eau, enseignes, lampes) décliné par la
taille, le matériau du quai et les accessoires tirés du « role » de la gare. numpy seul (voir tools/voie_maillages.py).

Repère d'une gare : u le long de la voie (suit la courbe), v = distance à l'axe de la voie du côté du quai, z au-dessus
de la plate-forme au droit de u. Les bâtiments sont droits et de niveau ; leurs soubassements descendent au terrain.
"""
import math

import numpy as np

import socle_voie as sv
from voie_geom import COUL, UP, Maillage, alea, assises, teinte

QUAI_V0 = 1.55                                   # nez du quai (gabarit : 1,30)
QUAI_V1 = 4.9
QUAI_H = sv.RAIL_H + 0.35


def prisme(M, mat, pts, P, prof_av, prof_ar, col):
    """Pierre taillée : polygone (a, z), sens direct vu de face, extrudé de prof_ar à prof_av (face avant et chants)."""
    pts = np.asarray(pts, float)
    n = len(pts)
    A = P(pts[:, 0], pts[:, 1], np.full(n, float(prof_av)))
    B = P(pts[:, 0], pts[:, 1], np.full(n, float(prof_ar)))
    if n == 6:
        M.faces(mat, np.array([[A[0], A[1], A[2], A[5]], [A[5], A[2], A[3], A[4]]]), col)
    elif n == 4:
        M.faces(mat, A[None], col)
    else:
        M.faces(mat, np.array([[A[0], A[i], A[i + 1]] for i in range(1, n - 1)]), col)
    M.faces(mat, np.array([[B[i], B[(i + 1) % n], A[(i + 1) % n], A[i]] for i in range(n)]), np.asarray(col) * 0.93)


class Repere:
    def __init__(s, g, chemin, sol):
        s.g = g
        s.c = np.asarray(chemin, float)                  # [x, y, z (absolu), tx, ty, s] tous les 2 m
        s.U = g["U"][0] + np.arange(len(s.c)) * g["U"][1]
        s.V = g["V"][0] + np.arange(sol.shape[1]) * g["V"][1]
        s.h = np.asarray(sol, float)                     # terrain relatif à g["z"]
        s.cote = g["cote"]
        s.z0 = g["z"]

    def voie(s, u):
        v = [np.interp(u, s.U, s.c[:, k]) for k in range(5)]
        return np.stack(v[:3], -1), np.stack(v[3:5], -1)

    def p(s, u, v, z=0.0):
        """z au-dessus de la plate-forme au droit de u (suit la pente)."""
        u, v, z = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(z, float))
        pos, t = s.voie(u)
        t = t / np.linalg.norm(t, axis=-1)[..., None]
        q = pos.copy()
        q[..., 0] += -t[..., 1] * v * s.cote
        q[..., 1] += t[..., 0] * v * s.cote
        q[..., 2] += z
        return q

    def sol(s, u, v):
        """Terrain (altitude absolue) sous le point (u, v)."""
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        i = np.clip((u - s.U[0]) / 2.0, 0, len(s.U) - 1.001)
        j = np.clip((v - s.V[0]) / 1.0, 0, len(s.V) - 1.001)
        a, b = i.astype(int), j.astype(int)
        f, g = i - a, j - b
        h = s.h
        return s.z0 + (h[a, b] * (1 - g) + h[a, b + 1] * g) * (1 - f) + (h[a + 1, b] * (1 - g) + h[a + 1, b + 1] * g) * f


class Local:
    """Repère droit et de niveau posé en (u, v) : x le long de la voie, y en s'en éloignant, z au-dessus du plancher.
    Avec cote = -1 le repère reste direct (x renversé)."""

    def __init__(s, r, u, v, plancher=None):
        pos, t = r.voie(np.float64(u))
        t = t / np.linalg.norm(t)
        n = np.array((-t[1], t[0], 0.0)) * r.cote
        s.x = np.array((t[0], t[1], 0.0)) * r.cote
        s.y, s.z = n, UP
        s.o = pos + n * v
        s.o[2] = pos[2] + (QUAI_H if plancher is None else plancher)
        s.r, s.u, s.v = r, u, v

    def __call__(s, x, y, z):
        x, y, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.asarray(z, float))
        return s.o + x[..., None] * s.x + y[..., None] * s.y + z[..., None] * s.z

    def sol(s, x, y):
        """Terrain sous (x, y), relatif au plancher."""
        return float(s.r.sol(s.u + x * s.r.cote, s.v + y) - s.o[2])

    def boite(s, M, mat, cx, cy, cz, lx, ly, lz, col, faces="xXyYzZ"):
        M.boites(mat, s(cx, cy, cz), s.x * lx / 2, s.y * ly / 2, s.z * lz / 2, col, faces)

    def poutre(s, M, mat, a, b, larg, ep, col, faces="xXyYzZ"):
        M.poutre(mat, s(*a), s(*b), larg, ep, col, faces)

    def mur(s, cote, demi_x, demi_y):
        """P(a, z, prof) d'une face du rectangle : 'av' (vers la voie), 'ar', 'g', 'd' ; a vers la droite vu de dehors."""
        def P(a, z, prof):
            a, z, prof = np.broadcast_arrays(np.asarray(a, float), np.asarray(z, float), np.asarray(prof, float))
            if cote == "av":
                return s(a, -demi_y - prof, z)
            if cote == "ar":
                return s(-a, demi_y + prof, z)
            if cote == "d":
                return s(demi_x + prof, a, z)
            return s(-demi_x - prof, -a, z)
        return P

    def soubassement(s, M, lx, ly, rng, bas_mini=-0.4):
        """Murets de pierre du plancher jusqu'au terrain."""
        xs, ys = np.linspace(-lx / 2, lx / 2, 7), np.linspace(-ly / 2, ly / 2, 5)
        bas = min(min(s.sol(x, y) for x in xs for y in ys), bas_mini) - 0.4
        for cote, demi in (("av", lx / 2), ("ar", lx / 2), ("g", ly / 2), ("d", ly / 2)):
            assises(M, s.mur(cote, lx / 2, ly / 2), -demi, demi, bas, -0.02, rng, 0.42, (0.5, 1.2), 0.06)
        return bas


def planches_mur(M, P, a0, a1, z0, z1, rng, col, ouvertures=(), larg=0.3, couvre_joint=True, mat="voie_bois", haut=None):
    """Bardage vertical à couvre-joints. ouvertures : (a0, a1, z0, z1) laissées vides."""
    n = max(1, int(round((a1 - a0) / larg)))
    bords = np.linspace(a0, a1, n + 1)
    haut = haut or (lambda a: z1)
    cols = teinte(col, n, rng, 0.14)
    for i, (g, d) in enumerate(zip(bords[:-1], bords[1:])):
        m = (g + d) / 2
        coupes = [(z0, haut(m))]
        for oa0, oa1, oz0, oz1 in ouvertures:
            if oa0 < m < oa1:
                nouv = []
                for za, zb in coupes:
                    if oz0 > za:
                        nouv.append((za, min(oz0, zb)))
                    if oz1 < zb:
                        nouv.append((max(oz1, za), zb))
                coupes = nouv
        for za, zb in coupes:
            if zb - za > 0.04:
                prisme(M, mat, [(g + 0.006, za), (d - 0.006, za), (d - 0.006, zb), (g + 0.006, zb)], P, 0.0, -0.05, cols[i])
                if couvre_joint:
                    prisme(M, mat, [(d - 0.03, za), (d + 0.03, za), (d + 0.03, zb), (d - 0.03, zb)], P, 0.028, 0.0, cols[i] * 0.8)


def fenetre(M, P, a, z, l, h, rng):
    """Fenêtre à petits carreaux, châssis clair, appui."""
    cadre = np.asarray(COUL["creme"]) * 0.95
    q = lambda a0, a1, z0, z1, av, ar, col, mat="voie_peinture": prisme(M, mat, [(a0, z0), (a1, z0), (a1, z1), (a0, z1)], P, av, ar, col)
    q(a - l / 2, a + l / 2, z, z + h, -0.06, -0.09, COUL["vitre"])
    for x0, x1 in ((a - l / 2 - 0.1, a - l / 2), (a + l / 2, a + l / 2 + 0.1)):
        q(x0, x1, z - 0.02, z + h + 0.02, 0.05, -0.06, cadre)
    q(a - l / 2 - 0.14, a + l / 2 + 0.14, z + h, z + h + 0.14, 0.08, -0.06, cadre)
    q(a - l / 2 - 0.16, a + l / 2 + 0.16, z - 0.1, z, 0.13, -0.06, cadre)
    q(a - 0.025, a + 0.025, z, z + h, -0.02, -0.06, cadre)
    for k in (1, 2):
        q(a - l / 2, a + l / 2, z + h * k / 3 - 0.02, z + h * k / 3 + 0.02, -0.025, -0.06, cadre)


def porte(M, P, a, z, l, h, rng, col=COUL["vert"]):
    q = lambda a0, a1, z0, z1, av, ar, c: prisme(M, "voie_peinture", [(a0, z0), (a1, z0), (a1, z1), (a0, z1)], P, av, ar, c)
    n = 5
    for i in range(n):
        q(a - l / 2 + i * l / n + 0.004, a - l / 2 + (i + 1) * l / n - 0.004, z, z + h, -0.03, -0.07, np.asarray(col) * rng.uniform(0.85, 1.1))
    for zz in (z + 0.25, z + h - 0.35):
        q(a - l / 2, a + l / 2, zz, zz + 0.12, 0.0, -0.03, np.asarray(col) * 0.8)
    for x0, x1 in ((a - l / 2 - 0.12, a - l / 2), (a + l / 2, a + l / 2 + 0.12)):
        q(x0, x1, z, z + h + 0.12, 0.06, -0.07, COUL["creme"])
    q(a - l / 2 - 0.12, a + l / 2 + 0.12, z + h, z + h + 0.14, 0.07, -0.07, COUL["creme"])
    q(a + l / 2 - 0.2, a + l / 2 - 0.12, z + 1.0, z + 1.08, 0.05, -0.03, COUL["noir"])


def pan_toit(M, L, x0, x1, y_bas, z_bas, y_haut, z_haut, rng, col, mat="voie_toit", rang=0.34):
    """Versant couvert de bardeaux en rangs qui se recouvrent."""
    d = np.array((y_haut - y_bas, z_haut - z_bas))
    lon = float(np.hypot(*d))
    d /= lon
    nrm = np.array((-d[1], d[0]))
    if nrm[1] < 0:
        nrm = -nrm
    n = max(2, int(lon / rang))
    faces, cols = [], []
    for i in range(n):
        a0, a1 = lon * i / n, lon * (i + 1) / n + 0.05
        x = x0
        while x < x1 - 0.01:
            xs = min(x1, x + rng.uniform(0.45, 0.95))
            e = rng.uniform(0.028, 0.05)
            p0 = (y_bas + d[0] * a0 + nrm[0] * e, z_bas + d[1] * a0 + nrm[1] * e)
            p1 = (y_bas + d[0] * a1, z_bas + d[1] * a1)
            q = [L(x + 0.008, p0[0], p0[1]), L(xs - 0.008, p0[0], p0[1]), L(xs - 0.008, p1[0], p1[1]), L(x + 0.008, p1[0], p1[1])]
            chant = [L(x + 0.008, p0[0] - nrm[0] * e, p0[1] - nrm[1] * e), L(xs - 0.008, p0[0] - nrm[0] * e, p0[1] - nrm[1] * e), q[1], q[0]]
            faces += [q, chant]
            c = teinte(col, 1, rng, 0.28)[0]
            cols += [c, c * 0.6]
            x = xs
    F = np.array(faces)
    # versant tourné vers -y ou vers +y : garder les faces vers le dehors
    n0 = np.cross(F[0, 1] - F[0, 0], F[0, 3] - F[0, 0])
    if n0[2] < 0:
        F = F[:, ::-1]
    M.faces(mat, F, np.array(cols))
    # voliges vues de dessous et planche de rive
    S = np.array([L(x0, y_bas, z_bas - 0.02), L(x1, y_bas, z_bas - 0.02), L(x1, y_haut, z_haut - 0.02), L(x0, y_haut, z_haut - 0.02)])
    if np.cross(S[1] - S[0], S[3] - S[0])[2] > 0:
        S = S[::-1]
    M.faces("voie_bois", S[None], np.asarray(COUL["planche"]) * 0.55)
    for x in (x0, x1):
        M.poutre("voie_peinture", L(x, y_bas, z_bas), L(x, y_haut, z_haut), 0.07, 0.2, np.asarray(COUL["creme"]) * 0.9)
    M.poutre("voie_bois", L(x0, y_bas, z_bas - 0.04), L(x1, y_bas, z_bas - 0.04), 0.07, 0.16, COUL["charpente"])


def maison(M, Mc, L, lx, ly, h, rng, ouvertures, col=COUL["planche"], toit=COUL["bardeau"], pente=0.62, debord=0.45, cheminee=True,
           soubassement=True):
    """Maison de bois à pignons : façade vers la voie (y négatif). ouvertures : [("porte"|"fenetre", face, a, largeur)]."""
    if soubassement:
        L.soubassement(M, lx, ly, rng)
    faite = h + pente * ly / 2
    for face, demi in (("av", lx / 2), ("ar", lx / 2), ("g", ly / 2), ("d", ly / 2)):
        P = L.mur(face, lx / 2, ly / 2)
        vides = []
        for genre, f, a, l in ouvertures:
            if f == face:
                vides.append((a - l / 2, a + l / 2, 0.0, 2.15) if genre == "porte" else (a - l / 2, a + l / 2, 0.95, 2.15))
        haut = None
        if face in ("g", "d"):
            haut = lambda a, h=h, ly=ly: h + pente * (ly / 2 - abs(a)) - 0.02
        planches_mur(M, P, -demi, demi, 0.0, h, rng, col, vides, haut=haut)
        for genre, f, a, l in ouvertures:
            if f == face:
                if genre == "porte":
                    porte(M, P, a, 0.0, l, 2.15, rng)
                else:
                    fenetre(M, P, a, 0.95, l, 1.2, rng)
        for c in (-demi, demi):                          # planches d'angle
            prisme(M, "voie_peinture", [(c - 0.09, 0), (c + 0.09, 0), (c + 0.09, h), (c - 0.09, h)], P, 0.05, -0.05, np.asarray(COUL["creme"]) * 0.85)
    for cote in (-1, 1):
        pan_toit(M, L, -lx / 2 - debord, lx / 2 + debord, cote * (ly / 2 + debord), h - pente * debord, 0.0, faite + 0.04, rng, toit)
    M.poutre("voie_bois", L(-lx / 2 - debord, 0, faite + 0.08), L(lx / 2 + debord, 0, faite + 0.08), 0.18, 0.12, COUL["charpente"])
    L.boite(M, "voie_bois", 0, 0, -0.04, lx, ly, 0.06, np.asarray(COUL["planche"]) * 0.7, "Z")
    if cheminee:
        cx = lx / 2 - 0.9
        assises(M, lambda a, z, prof: L(cx + np.asarray(a), 0.4 - 0.3 - np.asarray(prof), z), -0.32, 0.32, h - 0.1, faite + 0.8, rng, 0.2, (0.2, 0.4), 0.025)
        for x0, y0, fx, fy in ((cx - 0.32, 0.1, -1, 0), (cx + 0.32, 0.1, 1, 0), (cx, 0.74, 0, 1)):
            L.boite(M, "voie_pierre", x0 - fx * 0.05, y0 - fy * 0.05 + (0.32 if fx else 0), (h + faite + 0.7) / 2, 0.1 if fx else 0.64,
                    0.64 if fx else 0.1, faite - h + 0.9, teinte(COUL["pierre"], 1, rng)[0])
        L.boite(M, "voie_pierre", cx, 0.42, faite + 0.88, 0.8, 0.8, 0.14, COUL["pierre_claire"])
        M.cylindre("voie_metal", L(cx, 0.42, faite + 0.9), L(cx, 0.42, faite + 1.35), 0.14, 0.14, 8, COUL["fer"])
    L.boite(Mc, "voie_collision", 0, 0, h / 2, lx, ly, h, (1, 0, 1))


def enseigne(M, L, texte, x, y, z, larg, haut, rng, poteaux=True, sol=0.0):
    """Planche peinte au nom de la gare, lisible des deux faces."""
    L.boite(M, "voie_peinture", x, y, z, larg, 0.07, haut, COUL["vert"])
    for dz in (haut / 2 + 0.03, -haut / 2 - 0.03):
        L.boite(M, "voie_peinture", x, y, z + dz, larg + 0.14, 0.11, 0.07, COUL["creme"])
    for dx in (-larg / 2 - 0.035, larg / 2 + 0.035):
        L.boite(M, "voie_peinture", x + dx, y, z, 0.07, 0.11, haut, COUL["creme"])
    for sens in (-1, 1):
        M.texte(texte, L(x, y + sens * 0.047, z), L.x * -sens, UP, haut * 0.66, COUL["creme"], largeur=larg - 0.28)
    if poteaux:
        for dx in (-larg / 2 + 0.15, larg / 2 - 0.15):
            L.boite(M, "voie_bois", x + dx, y + 0.0, (z - haut / 2 + sol - 0.5) / 2, 0.14, 0.14, z - haut / 2 - sol + 0.5, COUL["charpente"])


def lampe(M, L, x, y, rng):
    M.cylindre("voie_metal", L(x, y, 0), L(x, y, 2.7), 0.07, 0.05, 8, COUL["fer"])
    M.cylindre("voie_metal", L(x, y, 0), L(x, y, 0.25), 0.14, 0.1, 8, COUL["fer"])
    L.boite(M, "voie_peinture", x, y, 2.95, 0.26, 0.26, 0.38, (0.75, 0.55, 0.2))
    for dx, dy in ((-0.14, -0.14), (0.14, -0.14), (0.14, 0.14), (-0.14, 0.14)):
        L.boite(M, "voie_metal", x + dx, y + dy, 2.95, 0.03, 0.03, 0.42, COUL["fer"])
    M.cylindre("voie_metal", L(x, y, 3.14), L(x, y, 3.34), 0.24, 0.02, 4, COUL["fer"])


def banc(M, L, x, y, rng):
    for k in range(3):
        L.boite(M, "voie_bois", x, y - 0.15 + k * 0.16, 0.46, 1.8, 0.13, 0.05, teinte(COUL["planche"], 1, rng)[0])
    for k in range(2):
        L.boite(M, "voie_bois", x, y + 0.27, 0.7 + k * 0.18, 1.8, 0.05, 0.13, teinte(COUL["planche"], 1, rng)[0])
    for dx in (-0.8, 0.8):
        L.boite(M, "voie_metal", x + dx, y, 0.22, 0.06, 0.45, 0.45, COUL["fer"])
        L.boite(M, "voie_metal", x + dx, y + 0.27, 0.65, 0.06, 0.05, 0.6, COUL["fer"])


def tonneau(M, p, rng, h=0.9, r=0.32):
    c = teinte(COUL["charpente"], 1, rng, 0.25)[0]
    p = np.asarray(p, float)
    M.cylindre("voie_bois", p, p + (0, 0, h / 2), r * 0.86, r, 10, c, "a")
    M.cylindre("voie_bois", p + (0, 0, h / 2), p + (0, 0, h), r, r * 0.86, 10, c, "b", c * 1.3)
    for z, k in ((0.12, 0.91), (h * 0.34, 0.98), (h * 0.66, 0.98), (h - 0.12, 0.91)):
        M.cylindre("voie_metal", p + (0, 0, z - 0.025), p + (0, 0, z + 0.025), r * k + 0.008, r * k + 0.008, 10, COUL["fer"], "")


def caisses(M, L, x, y, n, rng):
    for i in range(n):
        s = rng.uniform(0.45, 0.75)
        cx, cy = x + (i % 3) * 0.8 + rng.uniform(-0.1, 0.1), y + rng.uniform(-0.2, 0.2)
        z = 0.0
        L.boite(M, "voie_bois", cx, cy, z + s / 2, s, s, s, teinte(COUL["planche"], 1, rng, 0.3)[0])
        for dz in (0.06, s - 0.06):
            L.boite(M, "voie_bois", cx, cy, z + dz, s + 0.03, s + 0.03, 0.07, COUL["charpente"])


def chateau_eau(M, Mc, r, u, rng, v=4.6):
    L = Local(r, u, v, 0.0)
    bas = min(L.sol(x, y) for x in (-1.5, 1.5) for y in (-1.5, 1.5)) - 0.3
    R, h0, h1 = 1.75, 4.1, 6.8
    for x in (-1.3, 1.3):
        for y in (-1.3, 1.3):
            L.boite(M, "voie_pierre", x, y, (bas + 0.45) / 2, 0.6, 0.6, 0.45 - bas, COUL["pierre"])
            L.poutre(M, "voie_bois", (x, y, 0.45), (x * 0.86, y * 0.86, h0), 0.24, 0.24, COUL["charpente"])
    for a, b in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
        def q(c, z):
            k = 1.3 * (1 - 0.14 * (z - 0.45) / (h0 - 0.45))
            return (c[0] * k, c[1] * k, z)
        for z0, z1 in ((0.7, 2.3), (2.3, 3.9)):
            L.poutre(M, "voie_bois", q(a, z0), q(b, z1), 0.08, 0.16, COUL["charpente"])
            L.poutre(M, "voie_bois", q(b, z0), q(a, z1), 0.08, 0.16, COUL["charpente"])
        L.poutre(M, "voie_bois", q(a, 2.3), q(b, 2.3), 0.12, 0.18, COUL["charpente"])
    for y in np.linspace(-1.5, 1.5, 6):
        L.boite(M, "voie_bois", 0, y, h0 + 0.1, 3.4, 0.26, 0.2, COUL["charpente"])
    n = 28
    t = np.linspace(0, 2 * math.pi, n + 1)
    cols = teinte(COUL["charpente"], n, rng, 0.3) * 1.15
    for i in range(n):                                                       # douves
        a, b = t[i] + 0.008, t[i + 1] - 0.008
        P = [L(R * math.cos(a), R * math.sin(a), h0 + 0.2), L(R * math.cos(b), R * math.sin(b), h0 + 0.2),
             L(R * 0.96 * math.cos(b), R * 0.96 * math.sin(b), h1), L(R * 0.96 * math.cos(a), R * 0.96 * math.sin(a), h1)]
        F = np.array([P])
        nrm = np.cross(F[0, 1] - F[0, 0], F[0, 3] - F[0, 0])
        if np.dot(nrm, F[0, 0] - L(0, 0, h0 + 0.2)) < 0:
            F = F[:, ::-1]
        M.faces("voie_bois", F, cols[i])
    for z, k in ((h0 + 0.35, 1.0), (h0 + 0.85, 0.993), (h0 + 1.55, 0.982), (h1 - 0.25, 0.966)):
        M.cylindre("voie_metal", L(0, 0, z - 0.04), L(0, 0, z + 0.04), R * k + 0.015, R * k + 0.015, 28, COUL["rouille"], "")
    M.cylindre("voie_toit", L(0, 0, h1 - 0.02), L(0, 0, h1 + 1.0), R + 0.28, 0.08, 20, COUL["bardeau"], "a")
    M.cylindre("voie_metal", L(0, 0, h1 + 0.95), L(0, 0, h1 + 1.45), 0.06, 0.01, 6, COUL["fer"])
    # col de cygne : relevé le long de la voie, hors du gabarit (v >= 2,2)
    M.cylindre("voie_metal", L(0, -R * 0.9, h0 + 0.5), L(0, -R - 0.55, h0 + 0.35), 0.13, 0.13, 8, COUL["fer"])
    M.cylindre("voie_metal", L(0, -R - 0.5, h0 + 0.35), L(1.7, -R - 0.55, h0 - 0.25), 0.11, 0.09, 8, COUL["fer"])
    M.poutre("voie_metal", L(0, -R * 0.9, h1 - 0.2), L(1.2, -R - 0.55, h0 - 0.05), 0.02, 0.02, COUL["fer"])
    for k in range(17):
        L.boite(M, "voie_metal", -R - 0.12, 0, 0.5 + k * 0.36, 0.05, 0.4, 0.04, COUL["fer"])
    for y in (-0.2, 0.2):
        L.poutre(M, "voie_metal", (-R - 0.12, y, 0.1), (-R - 0.12, y, h1 + 0.1), 0.05, 0.05, COUL["fer"])
    Mc.cylindre("voie_collision", L(0, 0, bas), L(0, 0, h1), R, R, 10, (1, 0, 1))


# ------------------------------------------------------------------ accessoires selon le rôle
def voie_de_service(M, L, x0, x1, y, rng):
    """Bout de voie étroite (0,6 m) pour les wagonnets."""
    for d in (-0.3, 0.3):
        L.boite(M, "voie_metal", (x0 + x1) / 2, y + d, 0.11, x1 - x0, 0.05, 0.09, COUL["rouille"])
    for x in np.arange(x0 + 0.2, x1, 0.7):
        L.boite(M, "voie_bois", x + rng.uniform(-0.05, 0.05), y, 0.035, 0.18, 1.1, 0.07, teinte(COUL["traverse"], 1, rng, 0.4)[0], "xXyYZ")


def wagonnet(M, L, x, y, rng, charge=COUL["minerai"]):
    for dx in (-0.42, 0.42):
        for dy in (-0.36, 0.36):
            M.cylindre("voie_metal", L(x + dx, y + dy - 0.04, 0.3), L(x + dx, y + dy + 0.04, 0.3), 0.18, 0.18, 12, COUL["fer"])
        L.boite(M, "voie_metal", x + dx, y, 0.3, 0.07, 0.75, 0.07, COUL["fer"])
    L.boite(M, "voie_metal", x, y, 0.45, 1.4, 0.5, 0.1, COUL["fer"])
    a = [(-0.45, -0.28), (0.45, -0.28), (0.45, 0.28), (-0.45, 0.28)]
    b = [(-0.72, -0.5), (0.72, -0.5), (0.72, 0.5), (-0.72, 0.5)]
    bas = [L(x + p, y + q, 0.5) for p, q in a]
    haut = [L(x + p, y + q, 1.18) for p, q in b]
    col = teinte(COUL["rouille"], 1, rng, 0.2)[0]
    F = [[bas[i], bas[(i + 1) % 4], haut[(i + 1) % 4], haut[i]] for i in range(4)]
    M.faces("voie_metal", np.array(F), col)
    M.faces("voie_metal", np.array([f[::-1] for f in F]), col * 0.6)
    for i in range(4):
        M.poutre("voie_metal", haut[i], haut[(i + 1) % 4], 0.07, 0.07, col * 1.2)
    M.tas("voie_roche", L(x, y, 1.0), 0.66, 0.46, 0.45, charge, rng, 12, 3, 0.25)
    M.rochers([L(x + rng.uniform(-0.4, 0.4), y + rng.uniform(-0.2, 0.2), 1.28) for _ in range(5)], rng.uniform(0.08, 0.17, 5), rng, col=charge)


def rondin(M, p0, p1, r, rng):
    c = teinte(COUL["ecorce"], 1, rng, 0.3)[0]
    M.cylindre("voie_bois", p0, p1, r, r * 0.9, 11, c, "ab", teinte(COUL["coupe"], 1, rng, 0.2)[0])


def piles_de_troncs(M, Mc, L, x, y, rng, n=3):
    for k in range(n):
        cx = x + k * 3.0
        base = min(L.sol(cx, y - 3), L.sol(cx, y + 3), 0.0)
        r = rng.uniform(0.45, 0.62)
        rangs = [4, 3, 2] if r < 0.54 else [3, 2, 1]
        z = base + r
        for i, m in enumerate(rangs):
            for j in range(m):
                xx = cx + (j - (m - 1) / 2) * r * 2.02 * 0.72
                lon = rng.uniform(5.5, 6.8)
                rondin(M, L(xx, y - lon / 2 + rng.uniform(-0.3, 0.3), z), L(xx, y + lon / 2, z + rng.uniform(-0.05, 0.05)), r * 0.72 * rng.uniform(0.9, 1.08), rng)
            z += r * 0.72 * 1.75
        for sx in (-1, 1):
            L.boite(M, "voie_bois", cx + sx * (r * 0.72 * rangs[0] + 0.12), y - 2.0, base + 0.8, 0.18, 0.18, 1.7, COUL["charpente"])
            L.boite(M, "voie_bois", cx + sx * (r * 0.72 * rangs[0] + 0.12), y + 2.0, base + 0.8, 0.18, 0.18, 1.7, COUL["charpente"])
        L.boite(Mc, "voie_collision", cx, y, base + 1.0, r * 0.72 * rangs[0] * 2, 6.0, 2.0, (1, 0, 1))


def sechoir_peaux(M, L, x, y, rng):
    base = L.sol(x, y)
    for dx in (-1.6, 1.6):
        L.boite(M, "voie_bois", x + dx, y, base + 1.0, 0.12, 0.12, 2.2, COUL["charpente"])
    L.poutre(M, "voie_bois", (x - 1.75, y, base + 2.05), (x + 1.75, y, base + 2.05), 0.1, 0.1, COUL["charpente"])
    for i in range(4):
        cx = x - 1.2 + i * 0.8
        pts = [(-0.3, 0), (-0.14, 0.14), (0, 0.04), (0.14, 0.14), (0.3, 0), (0.22, -0.5), (0.34, -1.05), (0.1, -0.85), (0, -1.0), (-0.1, -0.85),
               (-0.34, -1.05), (-0.22, -0.5)]
        P = np.array([L(cx + a, y + rng.uniform(-0.03, 0.03), base + 1.9 + b) for a, b in pts])
        c = L(cx, y, base + 1.45)
        T = np.array([[c, P[j], P[(j + 1) % len(P)]] for j in range(len(P))])
        col = teinte(COUL["peau"], 1, rng, 0.35)[0]
        M.faces("voie_peinture", T, col)
        M.faces("voie_peinture", T[:, ::-1], col * 0.8)


def cloture(M, Mc, L, pts, rng, h=1.35):
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / 1.9))
        for i in range(n + 1):
            x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
            z = L.sol(x, y)
            M.cylindre("voie_bois", L(x, y, z - 0.3), L(x, y, z + h + rng.uniform(-0.04, 0.06)), 0.09, 0.075, 7,
                       teinte(COUL["charpente"], 1, rng, 0.3)[0], "b", COUL["coupe"])
            if i < n:
                xb, yb = x0 + (x1 - x0) * (i + 1) / n, y0 + (y1 - y0) * (i + 1) / n
                zb = L.sol(xb, yb)
                for f in (0.35, 0.65, 0.95):
                    M.poutre("voie_bois", L(x, y, z + h * f + rng.uniform(-0.03, 0.03)), L(xb, yb, zb + h * f + rng.uniform(-0.03, 0.03)),
                             0.05, 0.13, teinte(COUL["planche"], 1, rng, 0.35)[0] * 0.75, "yYzZ")
        Mc.poutre("voie_collision", L(x0, y0, L.sol(x0, y0) + h / 2), L(x1, y1, L.sol(x1, y1) + h / 2), 0.12, h, (1, 0, 1))


def glace(M, Mc, r, rng):
    """Glacière isolée à la sciure, blocs empilés sur madriers, traîneau, tas de sciure."""
    L = Local(r, -24.0, 9.5, None)
    maison(M, Mc, L, 7.0, 5.5, 3.4, rng, [("porte", "av", -1.6, 1.4), ("porte", "av", 1.6, 1.4)], np.asarray(COUL["planche"]) * 0.8, COUL["tole_rouge"],
           0.5, 0.6, False)
    for cx, cy, nx, ny, nz in ((-15.5, 6.6, 4, 3, 4), (-11.6, 6.8, 3, 2, 3), (20.0, 4.0, 3, 1, 2)):
        P = Local(r, cx, cy, None)
        for k in range(3):
            P.boite(M, "voie_bois", 0, (k - 1) * ny * 0.3, 0.05, nx * 0.95, 0.14, 0.1, COUL["charpente"])
        for k in range(nz):
            for i in range(nx - (k // 2)):
                for j in range(ny):
                    x = (i - (nx - k // 2 - 1) / 2) * 0.9 + rng.uniform(-0.04, 0.04)
                    y = (j - (ny - 1) / 2) * 0.66 + rng.uniform(-0.04, 0.04)
                    P.boite(M, "voie_glace", x, y, 0.1 + 0.27 + k * 0.56, 0.82, 0.58, 0.52, teinte(COUL["glace"], 1, rng, 0.14)[0])
        for i in range(10):
            P.boite(M, "voie_roche", rng.uniform(-nx * 0.5, nx * 0.5), rng.uniform(-ny * 0.45, ny * 0.45), 0.015, rng.uniform(0.3, 0.7),
                    rng.uniform(0.2, 0.5), 0.03, teinte(COUL["sciure"], 1, rng, 0.2)[0], "Zxy")
        P.boite(Mc, "voie_collision", 0, 0, nz * 0.28, nx * 0.9, ny * 0.66, nz * 0.56, (1, 0, 1))
    S = Local(r, -18.5, 11.5, None)
    M.tas("voie_roche", S(0, 0, min(S.sol(0, 0), 0.0) - 0.1), 2.2, 1.9, 1.7, COUL["sciure"], rng, 18, 5, 0.1)
    T = Local(r, -9.0, 8.5, None)
    for y in (-0.45, 0.45):
        T.boite(M, "voie_bois", 0, y, 0.12, 2.2, 0.09, 0.12, COUL["charpente"])
        T.poutre(M, "voie_bois", (1.1, y, 0.12), (1.45, y, 0.5), 0.09, 0.1, COUL["charpente"])
    for k in range(6):
        T.boite(M, "voie_bois", -0.9 + k * 0.36, 0, 0.24, 0.26, 1.05, 0.05, teinte(COUL["planche"], 1, rng)[0])
    for i in range(2):
        T.boite(M, "voie_glace", -0.45 + i * 0.95, 0, 0.53, 0.82, 0.6, 0.52, COUL["glace"])


def forge(M, Mc, r, rng):
    """Tas de charbon entre des cloisons, gueuses de fonte, forge ouverte avec sa cheminée et son enclume."""
    for k in range(3):
        C = Local(r, -13.5 - k * 3.6, 8.2, None)
        z = min(C.sol(0, 0), 0.0)
        M.tas("voie_roche", C(0, 0, z - 0.1), 1.6, 1.5, 1.5 + 0.3 * k, COUL["charbon"], rng, 18, 5, 0.22)
        amas(M, C, 0, 0, z - 0.1, 1.55, 1.45, 1.5 + 0.3 * k, COUL["charbon"], rng, 40)
        M.rochers([C(rng.uniform(-1.4, 1.4), rng.uniform(-1.4, 1.0), z + 0.15) for _ in range(26)], rng.uniform(0.08, 0.2, 26), rng, col=COUL["charbon"])
        for x in (-1.75, 1.75):
            for i in range(5):
                C.boite(M, "voie_bois", x, 0.1, z + 0.14 + i * 0.26, 0.1, 3.0, 0.22, teinte(COUL["traverse"], 1, rng, 0.3)[0])
        for i in range(6):
            C.boite(M, "voie_bois", 0, 1.65, z + 0.14 + i * 0.26, 3.5, 0.1, 0.22, teinte(COUL["traverse"], 1, rng, 0.3)[0])
        C.boite(Mc, "voie_collision", 0, 0.4, z + 0.6, 3.6, 2.6, 1.2, (1, 0, 1))
    F = Local(r, -25.0, 8.0, None)
    z = min(F.sol(0, 0), 0.0)
    F.soubassement(M, 6.0, 4.6, rng)
    for x in (-2.8, 0, 2.8):
        for y, h in ((-2.1, 2.8), (2.1, 3.4)):
            F.boite(M, "voie_bois", x, y, h / 2, 0.22, 0.22, h, COUL["charpente"])
    pan_toit(M, F, -3.5, 3.5, -2.8, 2.66, 2.6, 3.6, rng, COUL["tole_rouge"], "voie_toit", 0.5)
    planches_mur(M, F.mur("ar", 3.0, 2.2), -3.0, 3.0, 0.0, 3.3, rng, np.asarray(COUL["planche"]) * 0.6)
    assises(M, F.mur("av", 0.7, 0.55), -0.7, 0.7, 0.0, 0.95, rng, 0.24, (0.25, 0.55), 0.03)
    for face, demi in (("g", 0.55), ("d", 0.55), ("ar", 0.7)):
        assises(M, F.mur(face, 0.7, 0.55), -demi, demi, 0.0, 0.95, rng, 0.24, (0.25, 0.55), 0.03)
    F.boite(M, "voie_pierre", 0, 0, 0.98, 1.6, 1.3, 0.1, COUL["pierre"])
    F.boite(M, "voie_peinture", 0, 0, 1.05, 0.6, 0.5, 0.06, (0.9, 0.18, 0.02))
    assises(M, F.mur("av", 0.42, 0.42), -0.42, 0.42, 2.1, 5.6, rng, 0.24, (0.25, 0.5), 0.025)
    for face in ("g", "d", "ar"):
        assises(M, F.mur(face, 0.42, 0.42), -0.42, 0.42, 2.1, 5.6, rng, 0.24, (0.25, 0.5), 0.025)
    M.cylindre("voie_metal", F(0, 0, 5.5), F(0, 0, 6.2), 0.22, 0.22, 8, COUL["fer"])
    E = Local(r, -22.6, 6.6, None)
    E.boite(M, "voie_bois", 0, 0, 0.28, 0.45, 0.45, 0.56, COUL["ecorce"])
    E.boite(M, "voie_metal", 0, 0, 0.68, 0.2, 0.3, 0.22, COUL["fer"])
    E.boite(M, "voie_metal", 0, 0, 0.84, 0.62, 0.24, 0.12, COUL["fer"])
    M.cylindre("voie_metal", E(0.3, 0, 0.84), E(0.55, 0, 0.84), 0.07, 0.01, 6, COUL["fer"])
    for k in range(4):
        G = Local(r, -12.0 - k * 1.3, 4.0, None)
        for i in range(4):
            for j in range(5 - i):
                dx = (j - (4 - i) / 2) * 0.17
                if i % 2:
                    G.boite(M, "voie_metal", 0, dx, 0.07 + i * 0.13, 0.85, 0.13, 0.11, teinte(COUL["rouille"], 1, rng, 0.3)[0] * 0.8)
                else:
                    G.boite(M, "voie_metal", dx, 0, 0.07 + i * 0.13, 0.13, 0.85, 0.11, teinte(COUL["rouille"], 1, rng, 0.3)[0] * 0.8)


def mine(M, Mc, r, rng):
    """Voie de service et wagonnets chargés, tas de minerai, chevalet du câble à minerai."""
    V = Local(r, -19.0, 6.8, None)
    z = min(V.sol(0, 0), 0.0)
    V = Local(r, -19.0, 6.8, QUAI_H + z)
    voie_de_service(M, V, -9.0, 8.0, 0.0, rng)
    for x in (-5.5, -3.4, -1.3):
        wagonnet(M, V, x, 0.0, rng)
    V.boite(M, "voie_bois", 8.15, 0, 0.3, 0.3, 0.9, 0.35, COUL["charpente"])
    for cx, cy, rr in ((-25.0, 11.5, 2.4), (-20.0, 12.5, 2.0)):
        C = Local(r, cx, cy, None)
        zc = min(C.sol(0, 0), 0.0) - 0.15
        M.tas("voie_roche", C(0, 0, zc), rr, rr * 0.85, rr * 0.65, COUL["minerai"], rng, 16, 5, 0.25)
        amas(M, C, 0, 0, zc, rr, rr * 0.85, rr * 0.65, COUL["minerai"], rng, 90)
        M.rochers([C(rng.uniform(-rr, rr), rng.uniform(-rr, rr) * 0.8, zc + 0.2) for _ in range(20)], rng.uniform(0.1, 0.26, 20), rng, col=COUL["minerai"])
    T = Local(r, -13.0, 12.0, None)
    z = min(T.sol(x, y) for x in (-1.5, 1.5) for y in (-1.5, 1.5))
    H = 7.5
    for x in (-1.0, 1.0):
        for y in (-1.0, 1.0):
            T.poutre(M, "voie_bois", (x * 1.5, y * 1.5, z - 0.4), (x * 0.75, y * 0.75, H), 0.26, 0.26, COUL["charpente"])
    for h0, h1 in ((z + 0.4, z + 2.8), (z + 2.8, z + 5.0), (z + 5.0, H - 0.3)):
        k = lambda h: 1.5 - 0.75 * (h - z) / (H - z)
        for a, b in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            T.poutre(M, "voie_bois", (a[0] * k(h0), a[1] * k(h0), h0), (b[0] * k(h1), b[1] * k(h1), h1), 0.08, 0.14, COUL["charpente"])
            T.poutre(M, "voie_bois", (b[0] * k(h1), b[1] * k(h1), h1), (a[0] * k(h1), a[1] * k(h1), h1), 0.1, 0.16, COUL["charpente"])
    T.boite(M, "voie_bois", 0, 0, H + 0.1, 2.4, 1.9, 0.18, COUL["charpente"])
    for x in (-0.6, 0.6):
        M.cylindre("voie_metal", T(x, 0.55, H + 0.75), T(x, 0.75, H + 0.75), 0.6, 0.6, 16, COUL["fer"])
        T.boite(M, "voie_bois", x, 0.3, H + 0.55, 0.14, 0.14, 0.8, COUL["charpente"])
        T.poutre(M, "voie_metal", (x, 0.65, H + 1.35), (x, 14.0, H + 5.0), 0.035, 0.035, COUL["fer"])
    pan_toit(M, T, -1.4, 1.4, -1.35, H + 1.55, 1.2, H + 2.1, rng, COUL["bardeau"])
    for x, y in ((-1.1, -1.0), (1.1, -1.0), (-1.1, 0.9), (1.1, 0.9)):
        T.boite(M, "voie_bois", x, y, H + 0.95, 0.12, 0.12, 1.55, COUL["charpente"])
    b = (0.6, 6.0, H + 1.9)
    T.poutre(M, "voie_metal", b, (b[0], b[1], b[2] - 0.7), 0.04, 0.04, COUL["fer"])
    T.boite(M, "voie_metal", b[0], b[1], b[2] - 1.0, 0.8, 0.6, 0.55, COUL["rouille"])
    M.rochers([T(b[0] + rng.uniform(-0.25, 0.25), b[1] + rng.uniform(-0.15, 0.15), b[2] - 0.68) for _ in range(4)], rng.uniform(0.1, 0.18, 4), rng,
              col=COUL["minerai"])
    T.boite(Mc, "voie_collision", 0, 0, (z + 2.5) / 2 + 0.0, 2.6, 2.6, 2.5 - z, (1, 0, 1))


def bois(M, Mc, r, rng):
    L = Local(r, -25.0, 8.5, None)
    piles_de_troncs(M, Mc, L, -3.0, 0.0, rng, 4)
    for k in range(3):
        S = Local(r, -13.5 + k * 0.2, 9.0 + k * 1.9, None)
        sechoir_peaux(M, S, 0, 0, rng)
    B = Local(r, -13.0, 5.6, None)
    z = min(B.sol(0, 0), 0.0)
    rondin(M, B(-2.8, 0, z + 0.55), B(2.8, 0, z + 0.55), 0.55, rng)
    for x in (-1.9, 1.9):
        B.boite(M, "voie_bois", x, 0, z + 0.1, 0.3, 1.5, 0.2, COUL["charpente"])
    for k in range(14):
        rondin(M, B(3.6 + (k % 5) * 0.3, -0.5, z + 0.16 + (k // 5) * 0.27), B(3.6 + (k % 5) * 0.3, 0.5, z + 0.16 + (k // 5) * 0.27), 0.14, rng)


def betail(M, Mc, r, rng):
    """Corral à lisses, abreuvoir, quai d'embarquement, barre d'attache, foin, sacs de courrier."""
    L = Local(r, -22.0, 10.5, None)
    cloture(M, Mc, L, [(-9, -4.5), (7, -4.5), (7, 6), (-9, 6), (-9, -4.5)], rng)
    cloture(M, Mc, L, [(-1, -4.5), (-1, 6)], rng)
    z = L.sol(-5, 3)
    for k in (0, 1):
        for y in (-0.33, 0.33):
            L.boite(M, "voie_bois", -5, 3 + y, z + 0.4, 2.6, 0.08, 0.4, teinte(COUL["charpente"], 1, rng)[0])
        L.boite(M, "voie_bois", -5 + (k * 2 - 1) * 1.3, 3, z + 0.4, 0.08, 0.66, 0.45, COUL["charpente"])
    L.boite(M, "voie_glace", -5, 3, z + 0.5, 2.5, 0.6, 0.02, (0.05, 0.10, 0.11))
    for x, y in ((3.5, 3.5), (4.6, 3.0), (4.0, 3.3)):
        z = L.sol(x, y) + (0.55 if x == 4.0 else 0.0)
        L.boite(M, "voie_toit", x, y, z + 0.28, 1.05, 0.6, 0.55, teinte(COUL["foin"], 1, rng, 0.2)[0])
        for dx in (-0.25, 0.25):
            L.boite(M, "voie_metal", x + dx, y, z + 0.28, 0.03, 0.62, 0.57, COUL["fer"])
    R = Local(r, -10.5, 6.3, None)
    zr = min(R.sol(0, 0), 0.0)
    for k in range(10):                                           # rampe d'embarquement
        R.boite(M, "voie_bois", -2.6 + k * 0.29, 0, zr + (-zr) * 0.0 + 0.04 + k * 0.0, 0.26, 1.6, 0.06, teinte(COUL["planche"], 1, rng)[0])
    cloture(M, Mc, R, [(-2.6, -0.85), (0.3, -0.85)], rng, 1.2)
    cloture(M, Mc, R, [(-2.6, 0.85), (0.3, 0.85)], rng, 1.2)
    H = Local(r, -4.0, 9.5, None)
    zh = H.sol(0, 0)
    for x in (-1.6, 0, 1.6):
        H.boite(M, "voie_bois", x, 0, zh + 0.5, 0.14, 0.14, 1.1, COUL["charpente"])
    H.poutre(M, "voie_bois", (-1.75, 0, zh + 1.05), (1.75, 0, zh + 1.05), 0.12, 0.12, COUL["planche"])
    S = Local(r, 8.5, 3.9)
    for i in range(7):
        x, y = rng.uniform(-0.8, 0.8), rng.uniform(-0.35, 0.35)
        M.tas("voie_peinture", S(x, y, 0.0 if i < 5 else 0.25), 0.28, 0.2, 0.55, COUL["toile"], rng, 9, 4, 0.14)


def accessoires_de(role):
    role = role.lower()
    res = []
    for cle, mots in (("glace", ("glace",)), ("forge", ("charbon", "forge", "fonte")), ("mine", ("minier", "minerai", "argent", "plomb")),
                      ("bois", ("bois", "trappeurs", "fourrures", "forêt")), ("betail", ("bétail", "courrier", "relais"))):
        if any(m in role for m in mots):
            res.append(cle)
    return res[:1]


def touffes(M, pieds, rng, n=8):
    """Touffes d'herbe sèche (brins pliés), en peinture mate."""
    P = np.asarray(pieds, float)
    if not len(P):
        return
    m = len(P) * n
    a = rng.uniform(0, 2 * math.pi, m)
    h = rng.uniform(0.08, 0.3, m)
    d = np.stack([np.cos(a), np.sin(a), np.zeros(m)], 1)
    pied = np.repeat(P, n, 0) + d * rng.uniform(0, 0.18, m)[:, None] - (0, 0, 0.03)
    large = np.stack([-d[:, 1], d[:, 0], np.zeros(m)], 1) * 0.016
    pointe = pied + d * (h * 0.6)[:, None] + np.array((0, 0, 1.0)) * h[:, None]
    F = np.stack([pied - large, pied + large, pointe], 1)
    col = teinte((0.36, 0.29, 0.11), m, rng, 0.35)
    M.faces("voie_peinture", F, col)
    M.faces("voie_peinture", F[:, ::-1], col)


def amas(M, L, cx, cy, z, rx, ry, h, col, rng, n=70):
    """Petits blocs roulés sur un tas, pour casser la silhouette lisse."""
    a, f = rng.uniform(0, 2 * math.pi, n), rng.uniform(0.0, 1.0, n) ** 0.7
    pts = [L(cx + math.cos(t) * rx * (1 - k) * 1.05, cy + math.sin(t) * ry * (1 - k) * 1.05, z + h * k ** 0.9 + 0.03) for t, k in zip(a, 1 - f)]
    for teint, sel in ((0.75, slice(0, n // 2)), (1.45, slice(n // 2, n))):
        M.rochers(pts[sel], rng.uniform(0.07, 0.19, len(pts[sel])), rng, col=np.asarray(col) * teint)


def cour(M, r, rng):
    """Terre battue autour du bâtiment, à bords irréguliers, posée sur le terrain."""
    us = np.arange(-30.0, 20.01, 2.0)
    vv = np.array((QUAI_V1 + 0.05, 6.5, 8.5, 10.5, 12.0, 13.0))
    R = []
    for i, u in enumerate(us):
        v = vv.copy()
        v[-2:] += rng.uniform(-1.3, 1.0, 2)
        bout = min(i, len(us) - 1 - i)
        if bout < 4:                                                     # les bouts de la cour se perdent dans l'herbe
            v = QUAI_V1 + 0.05 + (v - QUAI_V1 - 0.05) * (0.12, 0.45, 0.7, 0.9)[bout] + rng.uniform(-0.25, 0.25, len(v)) * (v > QUAI_V1 + 0.1)
        x = np.full(len(v), u)
        q = r.p(x, v, 0.0)
        q[:, 2] = r.sol(x, v) + 0.035
        R.append(q)
    R = np.stack(R)
    if r.cote < 0:
        R = R[:, ::-1]
    col = teinte((0.13, 0.095, 0.062), (len(us) - 1) * (len(vv) - 1), rng, 0.16).reshape(len(us) - 1, len(vv) - 1, 3)
    M.nappe("voie_ballast", R, col)
    bord = R[:, -1 if r.cote > 0 else 0]
    k = rng.uniform(0, 1, (len(bord) - 1) * 3)
    i = np.repeat(np.arange(len(bord) - 1), 3)
    pts = bord[i] + (bord[i + 1] - bord[i]) * k[:, None]
    touffes(M, pts + np.column_stack([rng.uniform(-0.5, 0.5, (len(i), 2)), np.zeros(len(i))]), rng)


def semaphore(M, Mc, r, u, sens, rng):
    """Signal à bras : mât, aile rouge à bande blanche (côté opposé à la voie), lanterne, échelle."""
    L = Local(r, u, 2.75, 0.0)
    z = min(L.sol(0, 0), 0.0) - 0.4
    H = 6.2
    M.cylindre("voie_bois", L(0, 0, z), L(0, 0, H), 0.13, 0.085, 8, np.asarray(COUL["blanc"]) * 0.8, "b")
    L.boite(M, "voie_peinture", 0, 0, z + 1.3, 0.3, 0.3, 2.0, COUL["noir"])
    a = 0.55 if sens > 0 else 0.0                                             # un signal ouvert, l'autre fermé
    d = np.array((math.cos(a), -math.sin(a)))
    for k0, k1, col in ((0.1, 0.95, (0.35, 0.035, 0.02)), (0.95, 1.15, COUL["blanc"]), (1.15, 1.5, (0.35, 0.035, 0.02))):
        L.poutre(M, "voie_peinture", (0, d[0] * k0, H - 0.35 + d[1] * k0), (0, d[0] * k1, H - 0.35 + d[1] * k1), 0.05, 0.3, col)
    L.boite(M, "voie_metal", 0.17, 0, H - 0.35, 0.18, 0.18, 0.24, COUL["fer"])
    L.boite(M, "voie_glace", 0.27, 0, H - 0.35, 0.02, 0.1, 0.1, (0.5, 0.25, 0.02))
    M.cylindre("voie_metal", L(0, 0, H), L(0, 0, H + 0.35), 0.11, 0.0, 6, COUL["fer"])
    for k in range(14):
        L.boite(M, "voie_metal", -0.2, 0, 0.5 + k * 0.38, 0.03, 0.32, 0.03, COUL["fer"])
    for y in (-0.16, 0.16):
        L.poutre(M, "voie_metal", (-0.2, y, 0.2), (-0.2, y, H - 0.4), 0.03, 0.03, COUL["fer"])
    L.poutre(M, "voie_metal", (0.14, 0.0, 1.1), (0.14, 0.0, H - 0.4), 0.02, 0.02, COUL["fer"])         # tringle
    L.poutre(M, "voie_metal", (0.14, 0.0, 1.1), (0.55, 0.0, 0.75), 0.05, 0.05, COUL["fer"])
    L.boite(M, "voie_metal", 0.58, 0, 0.73, 0.18, 0.14, 0.18, COUL["fer"])
    Mc.cylindre("voie_collision", L(0, 0, z), L(0, 0, H), 0.18, 0.18, 8, (1, 0, 1))


def chariot(M, L, rng):
    """Diable à bagages à quatre roues : sacs de courrier, malles, bidons de lait."""
    for k in range(5):
        L.boite(M, "voie_bois", 0, -0.36 + k * 0.18, 0.62, 2.0, 0.165, 0.05, teinte(COUL["planche"], 1, rng, 0.25)[0] * 0.9)
    for x in (-0.95, 0.95):
        L.boite(M, "voie_bois", x, 0, 0.82, 0.07, 0.88, 0.34, COUL["charpente"])
    for x in (-0.7, 0.7):
        for y in (-0.48, 0.48):
            M.cylindre("voie_metal", L(x, y - 0.03, 0.31), L(x, y + 0.03, 0.31), 0.31, 0.31, 14, COUL["fer"], "")
            for i in range(4):
                c, t = math.cos(i * math.pi / 4) * 0.29, math.sin(i * math.pi / 4) * 0.29
                L.poutre(M, "voie_bois", (x - c, y, 0.31 - t), (x + c, y, 0.31 + t), 0.04, 0.04, COUL["charpente"])
        L.boite(M, "voie_metal", x, 0, 0.31, 0.06, 1.0, 0.06, COUL["fer"])
    L.poutre(M, "voie_bois", (1.0, 0, 0.5), (1.9, 0, 0.95), 0.06, 0.06, COUL["charpente"])
    L.boite(M, "voie_peinture", -0.55, 0.05, 0.86, 0.62, 0.46, 0.42, (0.10, 0.055, 0.03))            # malle cerclée
    for x in (-0.75, -0.35):
        L.boite(M, "voie_metal", x, 0.05, 0.86, 0.05, 0.48, 0.44, COUL["fer"])
    for x, y in ((0.15, -0.1), (0.3, 0.2)):
        M.tas("voie_peinture", L(x, y, 0.64), 0.27, 0.22, 0.42, COUL["toile"], rng, 9, 4, 0.14)
    for x, y in ((0.7, -0.18), (0.72, 0.2)):
        M.cylindre("voie_metal", L(x, y, 0.65), L(x, y, 1.1), 0.15, 0.15, 10, COUL["acier"], "")
        M.cylindre("voie_metal", L(x, y, 1.1), L(x, y, 1.24), 0.15, 0.07, 10, COUL["acier"], "")
        M.cylindre("voie_metal", L(x, y, 1.24), L(x, y, 1.3), 0.09, 0.09, 10, COUL["fer"], "b")


def annexes(M, Mc, r, rng, g, L, lx, ly, h):
    cour(M, r, rng)
    libre = g.get("libre", [46.0, 46.0])                  # distance au premier ouvrage, côtés -u et +u
    for u, sens, place in ((-27.0, -1, libre[0]), (27.0, 1, libre[1])):
        semaphore(M, Mc, r, sens * min(abs(u), max(place - 2.5, 19.0)), sens, rng)
    chariot(M, Local(r, -4.6, QUAI_V1 - 1.25), rng)
    Mc.poutre("voie_collision", r.p(-5.6, QUAI_V1 - 1.25, QUAI_H + 0.45), r.p(-3.6, QUAI_V1 - 1.25, QUAI_H + 0.45), 0.9, 0.9, (1, 0, 1))
    # horloge, cloche et affiches sur la façade
    y = -ly / 2 - 0.04
    M.cylindre("voie_peinture", L(-lx * 0.08, y, 2.72), L(-lx * 0.08, y - 0.08, 2.72), 0.3, 0.3, 20, COUL["noir"], "")
    M.cylindre("voie_peinture", L(-lx * 0.08, y - 0.05, 2.72), L(-lx * 0.08, y - 0.075, 2.72), 0.26, 0.26, 20, COUL["blanc"], "b")
    for a, lg in ((0.0, 0.19), (1.9, 0.13)):
        L.poutre(M, "voie_metal", (-lx * 0.08, y - 0.09, 2.72), (-lx * 0.08 + math.sin(a) * lg, y - 0.09, 2.72 + math.cos(a) * lg), 0.025, 0.012, COUL["noir"])
    for x, col in ((lx * 0.05, (0.42, 0.30, 0.13)), (-lx * 0.21, (0.33, 0.07, 0.04))):
        L.boite(M, "voie_peinture", x, y, 1.55, 0.62, 0.025, 0.86, COUL["creme"])
        L.boite(M, "voie_peinture", x, y - 0.014, 1.63, 0.52, 0.012, 0.56, col)
        for k in range(3):
            L.boite(M, "voie_peinture", x, y - 0.016, 1.28 - k * 0.055 + 0.04, 0.44 - k * 0.08, 0.008, 0.025, COUL["noir"])
    B = (lx * 0.29, y - 0.22, 2.55)
    L.poutre(M, "voie_metal", (B[0], y, 2.8), (B[0], B[1], 2.8), 0.03, 0.03, COUL["fer"])
    M.cylindre("voie_metal", L(B[0], B[1], 2.78), L(B[0], B[1], 2.55), 0.06, 0.15, 12, (0.30, 0.19, 0.05), "")
    # gouttières et descentes, volets, lanterne de porte, bûcher contre le pignon, tonneau à eau de pluie
    for cote in (-1, 1):
        yg = cote * (ly / 2 + 0.47)
        M.cylindre("voie_metal", L(-lx / 2 - 0.45, yg, h - 0.34), L(lx / 2 + 0.45, yg, h - 0.34), 0.065, 0.065, 8, COUL["fer"], "ab")
        x = cote * (lx / 2 + 0.12)
        L.poutre(M, "voie_metal", (x, yg, h - 0.36), (x, cote * (ly / 2 + 0.07), h - 0.75), 0.07, 0.07, COUL["fer"])
        L.poutre(M, "voie_metal", (x, cote * (ly / 2 + 0.07), h - 0.75), (x, cote * (ly / 2 + 0.07), 0.25), 0.07, 0.07, COUL["fer"])
    for a, f in ((0.0, "g"), (0.0, "d")):
        P = L.mur(f, lx / 2, ly / 2)
        for s in (-1, 1):                                                     # volets ouverts, à lames
            c = a + s * 0.83
            prisme(M, "voie_peinture", [(c - 0.24, 0.93), (c + 0.24, 0.93), (c + 0.24, 2.17), (c - 0.24, 2.17)], P, 0.07, 0.03, COUL["vert"])
            for k in range(6):
                z = 1.02 + k * 0.19
                prisme(M, "voie_peinture", [(c - 0.2, z), (c + 0.2, z), (c + 0.2, z + 0.11), (c - 0.2, z + 0.11)], P, 0.095, 0.07,
                       np.asarray(COUL["vert"]) * 1.35)
    xl = -lx * 0.08 + 0.95
    L.poutre(M, "voie_metal", (xl, -ly / 2, 2.35), (xl, -ly / 2 - 0.28, 2.35), 0.03, 0.03, COUL["fer"])
    L.boite(M, "voie_glace", xl, -ly / 2 - 0.3, 2.17, 0.17, 0.17, 0.25, (0.6, 0.42, 0.12))
    M.cylindre("voie_metal", L(xl, -ly / 2 - 0.3, 2.3), L(xl, -ly / 2 - 0.3, 2.44), 0.15, 0.02, 6, COUL["fer"])
    xb = -lx / 2 - 0.32
    zb0 = L.sol(xb, 1.2)
    for k in range(5):
        for i in range(int(2.2 / 0.2) - k % 2):
            yb = -0.1 + i * 0.2 + (k % 2) * 0.1
            M.cylindre("voie_bois", L(xb - 0.24, yb, zb0 + 0.1 + k * 0.175), L(xb + 0.2, yb, zb0 + 0.1 + k * 0.175), 0.095, 0.09, 6,
                       teinte(COUL["ecorce"], 1, rng, 0.35)[0], "a", teinte(COUL["coupe"], 1, rng, 0.25)[0])
    xt, yt = lx / 2 + 0.55, ly / 2 + 0.1
    tonneau(M, L(xt, yt, L.sol(xt, yt)), rng, 1.0, 0.38)
    # barrière blanche au fond de la cour, ouverte au milieu
    F = Local(r, 0.0, 13.4, None)
    for a, b in ((-20.0, -3.0), (3.0, 14.0)):
        n = max(2, int((b - a) / 2.2))
        xs = np.linspace(a, b, n + 1)
        for i, x in enumerate(xs):
            z = F.sol(x, 0)
            F.boite(M, "voie_peinture", x, 0, z + 0.5, 0.12, 0.12, 1.2, np.asarray(COUL["blanc"]) * 0.75)
            if i < n:
                zb = F.sol(xs[i + 1], 0)
                for hh in (0.55, 0.95):
                    F.poutre(M, "voie_peinture", (x, 0, z + hh), (xs[i + 1], 0, zb + hh), 0.04, 0.11, np.asarray(COUL["blanc"]) * 0.7)
                F.poutre(M, "voie_peinture", (x, 0, z + 0.55), (xs[i + 1], 0, zb + 0.95), 0.03, 0.08, np.asarray(COUL["blanc"]) * 0.65)
        Mc.poutre("voie_collision", F(a, 0, F.sol(a, 0) + 0.55), F(b, 0, F.sol(b, 0) + 0.55), 0.12, 1.1, (1, 0, 1))


def parametres(g):
    role = g.get("role", "").lower()
    acc = accessoires_de(role)
    return {"accessoires": acc, "quai": "bois" if acc and acc[0] in ("glace", "bois", "betail") else "pierre",
            "grand": "bourg" in role or "voyageurs" in role}


def gare(g, chemin, sol):
    if g.get("genre") == "ville":
        import voie_gare_ville                                  # ici : ce module se sert des aides de celui-ci
        return voie_gare_ville.gare(g, chemin, sol)
    M, Mc = Maillage(), Maillage()
    r = Repere(g, chemin, sol)
    rng = alea("gare", g["nom"])
    par = parametres(g)
    u0, u1 = -18.0, 18.0
    us = np.arange(u0, u1 + 0.01, 2.0)
    # ---------------- quai
    def devant(a, z, prof):                                     # face vers la voie ; a vers la droite vu depuis la voie
        a, z, prof = np.broadcast_arrays(np.asarray(a, float), np.asarray(z, float), np.asarray(prof, float))
        return r.p(a * r.cote, QUAI_V0 - prof, z)

    def arriere(a, z, prof):
        a, z, prof = np.broadcast_arrays(np.asarray(a, float), np.asarray(z, float), np.asarray(prof, float))
        return r.p(-a * r.cote, QUAI_V1 + prof, z)
    bas = float(np.min(r.sol(us, QUAI_V1) - r.voie(us)[0][:, 2])) - 0.4
    if par["quai"] == "pierre":
        assises(M, devant, u0, u1, -0.25, QUAI_H - 0.1, rng, 0.34, (0.55, 1.3), 0.06)
        assises(M, arriere, u0, u1, min(bas, -0.25), QUAI_H - 0.1, rng, 0.4, (0.55, 1.3), 0.05)
        for a, b in zip(np.arange(u0, u1, 1.2), np.arange(u0, u1, 1.2) + 1.2):
            prisme(M, "voie_pierre", [(a + 0.01, QUAI_H - 0.1), (b - 0.01, QUAI_H - 0.1), (b - 0.01, QUAI_H + 0.02), (a + 0.01, QUAI_H + 0.02)],
                   devant, 0.1, -0.45, teinte(COUL["pierre_claire"], 1, rng, 0.12)[0])
            P = r.p(np.array((a, b, b, a)) * r.cote, np.array((QUAI_V0 - 0.1,) * 2 + (QUAI_V0 + 0.45,) * 2), QUAI_H + 0.02)
            M.faces("voie_pierre", P[None] if np.cross(P[1] - P[0], P[3] - P[0])[2] > 0 else P[None, ::-1], teinte(COUL["pierre_claire"], 1, rng, 0.12)[0])
        vv = np.linspace(QUAI_V0 + 0.45, QUAI_V1 + 0.1, 5)
        R = np.stack([r.p(u, vv, QUAI_H + rng.uniform(-0.008, 0.008, 5)) for u in us])
        if r.cote < 0:
            R = R[:, ::-1]
        M.nappe("voie_ballast", R, teinte(COUL["ballast"], (len(us) - 1) * 4, rng, 0.2).reshape(len(us) - 1, 4, 3) * 1.5)
    else:
        for u in np.arange(u0 + 0.14, u1, 0.27):                    # madriers en travers
            P0, P1 = r.p(u, QUAI_V0 - 0.05, QUAI_H - 0.035), r.p(u, QUAI_V1 + 0.05, QUAI_H - 0.035)
            M.poutre("voie_bois", P0, P1, 0.25, 0.07, teinte(COUL["planche"], 1, rng, 0.25)[0])
        for v in (QUAI_V0 + 0.15, (QUAI_V0 + QUAI_V1) / 2, QUAI_V1 - 0.15):
            for a, b in zip(us[:-1], us[1:]):
                M.poutre("voie_bois", r.p(a, v, QUAI_H - 0.18), r.p(b, v, QUAI_H - 0.18), 0.16, 0.22, COUL["charpente"])
        for u in us[::2]:
            for v in (QUAI_V0 + 0.15, (QUAI_V0 + QUAI_V1) / 2, QUAI_V1 - 0.15):
                zs = float(r.sol(u, v) - r.voie(np.float64(u))[0][2]) - 0.4
                M.poutre("voie_bois", r.p(u, v, min(zs, -0.3)), r.p(u, v, QUAI_H - 0.2), 0.2, 0.2, COUL["charpente"])
        for a, b in zip(us[:-1:2], us[2::2]):
            M.poutre("voie_bois", r.p(a, QUAI_V1 - 0.1, -0.2), r.p(b, QUAI_V1 - 0.1, QUAI_H - 0.3), 0.06, 0.14, COUL["charpente"])
    for bout, sens in ((u0, -1), (u1, 1)):                        # marches aux deux bouts
        for k in range(4):
            u = bout + sens * (0.17 + k * 0.32)
            z = QUAI_H - 0.2 * (k + 1)
            M.poutre("voie_bois", r.p(u, QUAI_V0 + 0.35, z - 0.03), r.p(u, QUAI_V1 - 0.2, z - 0.03), 0.34, 0.07, teinte(COUL["planche"], 1, rng)[0])
        for v in (QUAI_V0 + 0.35, QUAI_V1 - 0.2):
            M.poutre("voie_bois", r.p(bout, v, QUAI_H - 0.25), r.p(bout + sens * 1.45, v, -0.05), 0.08, 0.3, COUL["charpente"])
    for a, b in zip(us[:-1], us[1:]):
        Mc.poutre("voie_collision", r.p(a, (QUAI_V0 + QUAI_V1) / 2, QUAI_H / 2 - 0.1), r.p(b, (QUAI_V0 + QUAI_V1) / 2, QUAI_H / 2 - 0.1),
                  QUAI_V1 - QUAI_V0, QUAI_H + 0.2, (1, 0, 1))
    for bout, sens in ((u0, -1), (u1, 1)):
        P = r.p(np.array((bout + sens * 1.5, bout, bout, bout + sens * 1.5)), np.array((QUAI_V0, QUAI_V0, QUAI_V1, QUAI_V1)), np.array((0.0, QUAI_H, QUAI_H, 0.0)))
        if np.cross(P[1] - P[0], P[3] - P[0])[2] < 0:
            P = P[::-1]
        Mc.faces("voie_collision", P[None], (1, 0, 1))
    # ---------------- bâtiment des voyageurs
    lx, ly, h = (12.0, 6.0, 3.5) if par["grand"] else (8.5, 5.0, 3.1)
    v_maison = QUAI_V1 + ly / 2 + 0.15
    L = Local(r, 0.0, v_maison)
    ouv = [("porte", "av", -lx * 0.08, 1.15), ("fenetre", "av", -lx * 0.33, 1.1), ("fenetre", "av", lx * 0.2, 1.1), ("fenetre", "av", lx * 0.37, 0.9),
           ("fenetre", "g", 0.0, 1.0), ("fenetre", "d", 0.0, 1.0), ("fenetre", "ar", -lx * 0.2, 1.0), ("fenetre", "ar", lx * 0.2, 1.0)]
    col_maison = (np.asarray(COUL["planche"]) * 0.9, (0.19, 0.075, 0.045), (0.30, 0.22, 0.11))[sum(map(ord, g["nom"])) % 3]
    maison(M, Mc, L, lx, ly, h, rng, ouv, col_maison)
    # auvent sur le quai
    y_a = -ly / 2
    profond = 2.3
    pan_toit(M, L, -lx / 2 - 0.3, lx / 2 + 0.3, y_a - profond, h - 0.55, y_a, h - 0.05, rng, COUL["bardeau"])
    for x in np.linspace(-lx / 2, lx / 2, 4 if par["grand"] else 3):
        L.boite(M, "voie_bois", x, y_a - profond + 0.2, (h - 0.65) / 2, 0.16, 0.16, h - 0.65, COUL["charpente"])
        L.poutre(M, "voie_bois", (x, y_a - profond + 0.2, h - 1.3), (x, y_a - 0.9, h - 0.55), 0.09, 0.11, COUL["charpente"])
        L.poutre(M, "voie_bois", (x, y_a - profond + 0.2, h - 0.62), (x, y_a, h - 0.14), 0.1, 0.14, COUL["charpente"])
    L.poutre(M, "voie_bois", (-lx / 2 - 0.3, y_a - profond + 0.2, h - 0.62), (lx / 2 + 0.3, y_a - profond + 0.2, h - 0.62), 0.14, 0.16, COUL["charpente"])
    for k in np.arange(-lx / 2 - 0.25, lx / 2 + 0.3, 0.22):          # lambrequin découpé
        L.boite(M, "voie_peinture", k, y_a - profond + 0.02, h - 0.72 - 0.05 * (int(round((k + lx) / 0.22)) % 2), 0.19, 0.035, 0.24, COUL["creme"])
    larg_nom = min(lx - 1.0, 0.33 * len(g["nom"]) + 0.6)
    enseigne(M, L, g["nom"], 0, y_a - profond - 0.02, h - 0.35, larg_nom, 0.56, rng, poteaux=False)
    for bout in (-1, 1):
        E = Local(r, bout * 14.6, QUAI_V1 - 0.45)
        enseigne(M, E, g["nom"], 0, 0, 2.05, min(6.0, 0.27 * len(g["nom"]) + 0.6), 0.5, rng)
    for u in (-10.5, 7.0, 16.5):
        lampe(M, Local(r, u, QUAI_V1 - 0.5), 0, 0, rng)
    for u in (-7.8, 4.6):
        banc(M, Local(r, u, QUAI_V1 - 0.55), 0, 0, rng)
    B = Local(r, 10.0, 4.1)
    for x, y in ((0, 0), (0.7, 0.15), (0.3, 0.65)):
        tonneau(M, B(x, y, 0), rng)
    caisses(M, Local(r, -14.0, 3.9), 0, 0, 4, rng)
    # ---------------- château d'eau puis accessoires du rôle, à l'opposé
    place = g.get("libre", [46.0, 46.0])[1]
    if place >= 27:
        chateau_eau(M, Mc, r, 23.5, rng)
    else:                                                      # un viaduc ou un tunnel tout près : le réservoir passe derrière le quai
        chateau_eau(M, Mc, r, 11.5, rng, 10.6)
    annexes(M, Mc, r, rng, g, L, lx, ly, h)
    for a in par["accessoires"]:
        {"glace": glace, "forge": forge, "mine": mine, "bois": bois, "betail": betail}[a](M, Mc, r, rng)
    return M, Mc
