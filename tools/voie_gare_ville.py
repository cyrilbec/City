"""La gare de La Nouvelle-Orléans (genre « ville ») : appelée par voie_gares.gare(). numpy seul, comme le reste de la voie.

Brique et crépi, un étage au centre sous une croupe d'ardoise, deux ailes basses, arcade vers la ville, marquise de fonte sur le quai,
halle de marchandises et château d'eau aux bouts. Années 1900, état de 1926.

Repère local (voie_gares.Local) posé sur l'axe de la voie : x le long de la voie, y en s'éloignant vers la ville, z au-dessus du quai.
Le quai et le bâtiment sont de niveau. Emprise : |x| < 44, y < 32.

Matière « voie_brique » : une seule pour la maçonnerie et l'ardoise, le mode est donné par le signe des UV (mètres) :
    u >= 0, v >= 0 : brique apparente (v = hauteur au-dessus du quai + 2) ; u < 0 : crépi sur brique ; v < 0 : ardoise (-v = distance à l'égout).
Le dessin est fait par unreal/scripts/voie_mat.py et, pour les essais, par tools/voie_rendu.py.
"""
import math

import numpy as np

import voie_gares as vg
from voie_geom import COUL, UP, Maillage, alea, teinte

B = "voie_brique"
C = {
    "brique": (0.270, 0.098, 0.055), "crepi": (0.560, 0.420, 0.235), "moulure": (0.640, 0.565, 0.410), "ardoise": (0.082, 0.090, 0.102),
    "tuile": (0.340, 0.115, 0.050), "fonte": (0.018, 0.050, 0.040), "colonne": (0.030, 0.092, 0.066), "volet": (0.022, 0.075, 0.055), "boiserie": (0.60, 0.53, 0.38),
    "ciel": (0.270, 0.430, 0.440), "cuivre": (0.170, 0.360, 0.290), "pave": (0.200, 0.105, 0.072), "dalle": (0.330, 0.305, 0.260),
    "nuit": (0.020, 0.024, 0.026), "store": (0.420, 0.350, 0.210), "rouge": (0.300, 0.030, 0.018), "laiton": (0.380, 0.230, 0.060),
    "globe": (0.800, 0.740, 0.580), "feuille": (0.055, 0.130, 0.030), "papier": (0.600, 0.520, 0.360), "faite": (0.175, 0.098, 0.070), "plomb": (0.150, 0.158, 0.165),
    "latte": (0.800, 0.760, 0.640), "coquille": (0.300, 0.272, 0.212), "cuir": (0.130, 0.060, 0.028),
}
# ---- plan (mètres)
XC, YA, YB, ZC = 8.5, 9.5, 21.0, 8.6                    # corps central : demi-longueur, façade voie, façade ville, égout
XW, YWA, YWB, ZW = 21.5, 10.3, 20.2, 5.3                # ailes
YL, YP, ZT = 23.7, 25.0, 5.0                            # nu de l'arcade des ailes, du porche central ; dessus de la terrasse
AVC, SAV = 3.9, 1.2                                     # avant-corps central : demi-largeur, saillie
PC, DC = 0.62, 1.15                                     # pente et débord du grand toit
PW, DW = 0.50, 0.90                                     # ailes
X_QUAI, Y_NEZ, Y_QUAI = 36.0, vg.QUAI_V0, 10.3
X_MARQ, Y_M0, Y_M1, Z_M0, Z_M1 = 30.0, 1.95, 10.3, 3.78, 4.62         # marquise : rive côté voie, rive arrière
Y_COL = 3.7                                             # file de colonnes

# ---- lettres dessinées au trait (grille 4 x 6), pour les petites inscriptions : deux triangles par trait
_L = {
    "A": "00 26 40|0.8,2 3.2,2", "B": "00 06 36 45 44 33 03|33 42 41 30 00", "C": "45 36 16 05 01 10 30 41", "D": "00 06 2.6,6 4,4.6 4,1.4 2.6,0 00",
    "E": "40 00 06 46|03 33", "F": "00 06 46|03 33", "G": "45 36 16 05 01 10 30 41 43 23", "H": "00 06|40 46|03 43", "I": "20 26", "J": "46 41 30 10 01",
    "K": "00 06|46 03 40", "L": "06 00 40", "M": "00 06 2,2.5 46 40", "N": "00 06 40 46", "O": "10 01 05 16 36 45 41 30 10", "P": "00 06 36 45 44 33 03",
    "Q": "10 01 05 16 36 45 41 30 10|22 40", "R": "00 06 36 45 44 33 03|23 40", "S": "45 36 16 05 04 13 33 42 41 30 10 01", "T": "06 46|26 20",
    "U": "06 01 10 30 41 46", "V": "06 20 46", "W": "06 10 24 30 46", "X": "00 46|06 40", "Y": "06 23 46|23 20", "Z": "06 46 00 40",
    "0": "10 01 05 16 36 45 41 30 10", "1": "1,4.5 26 20", "2": "05 16 36 45 44 00 40", "3": "05 16 36 45 44 33 13|33 42 41 30 10 01", "4": "30 36 02 42",
    "5": "46 06 0,3.5 3,3.5 42 41 30 10 01", "6": "45 36 16 05 01 10 30 41 42 33 03", "7": "06 46 10", "8": "13 04 05 16 36 45 44 33 13 02 01 10 30 41 42 33",
    "9": "01 10 30 41 45 36 16 05 04 13 43", "'": "26 2,4.6", ".": "20 2,0.7", ":": "21 2,1.7|24 2,4.7", "-": "13 33", "&": "40 05 16 25 01 10 20 42", "/": "00 46",
}
FINES = "I'.:1"


def _trait(code):
    res = []
    for ligne in code.split("|"):
        res.append([tuple(float(v) for v in (m.split(",") if "," in m else m)) for m in ligne.split()])
    return res


LETTRES = {k: _trait(v) for k, v in _L.items()}


def avance(c):
    return 0.55 if c == " " else 0.36 if c in FINES else 0.86


class SansTas:
    """Le maillage, sans ses tas : les sacs en cône du chariot commun sont remplacés ici par de vrais sacs."""
    def __init__(s, M):
        s._M = M

    def __getattr__(s, nom):
        return getattr(s._M, nom)

    def tas(s, *a, **k):
        pass


class Gare:
    def __init__(s, g, chemin, sol):
        s.g, s.M, s.Mc = g, Maillage(), Maillage()
        s.r = vg.Repere(g, chemin, sol)
        s.rng = alea("gare", g["nom"])
        s.L = vg.Local(s.r, 0.0, 0.0)

    # ------------------------------------------------ outils
    def w(s, p):
        p = np.asarray(p, float)
        return s.L(p[..., 0], p[..., 1], p[..., 2])

    def ton(s, col, amp=0.12):
        return teinte(col, 1, s.rng, amp)[0]

    def ici(s, x, y):
        """Repère de voie_gares posé sur le quai en (x, y)."""
        return vg.Local(s.r, x * s.r.cote, y)

    def face(s, cote, x0, x1, y0, y1):
        """P(a, z, prof) d'une face du rectangle ; a croît vers la droite vu de dehors : x (av), -x (ar), y (d), -y (g)."""
        def P(a, z, prof):
            a, z, prof = np.broadcast_arrays(np.asarray(a, float), np.asarray(z, float), np.asarray(prof, float))
            if cote == "av":
                return s.L(a, y0 - prof, z)
            if cote == "ar":
                return s.L(-a, y1 + prof, z)
            if cote == "d":
                return s.L(x1 + prof, a, z)
            return s.L(x0 - prof, -a, z)
        return P

    def loc(s, p):
        """Point du monde ramené en repère local."""
        v = np.asarray(p) - s.L.o
        return v @ s.L.x, v @ s.L.y, v @ s.L.z

    @staticmethod
    def dos(P, ep):
        """La même paroi vue de l'autre côté (a change de signe), à l'épaisseur ep."""
        return lambda a, z, prof: P(-np.asarray(a, float), z, -ep - np.asarray(prof, float))

    def quads(s, mat, P, col, vers=None, uv=None):
        """Facettes en repère local ; vers : direction que doivent regarder les normales."""
        P = np.asarray(P, float)
        if P.ndim == 2:
            P = P[None]
        col = np.broadcast_to(np.asarray(col, float), (len(P), 3))
        if vers is not None:
            n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
            if P.shape[1] == 4:
                n = n + np.cross(P[:, 2] - P[:, 0], P[:, 3] - P[:, 0])
            tourne = n @ np.asarray(vers, float) < 0
            P = np.where(tourne[:, None, None], P[:, ::-1], P)
            if uv is not None:
                uv = np.where(tourne[:, None, None], np.asarray(uv)[:, ::-1], uv)
        s.M.faces(mat, s.w(P), col, uv)

    def deux_faces(s, mat, P, col, ombre=0.75):
        P = np.asarray(P, float)
        col = np.broadcast_to(np.asarray(col, float), (len(P), 3))
        s.quads(mat, np.concatenate([P, P[:, ::-1]]), np.concatenate([col, col * ombre]))

    def mac(s, P, Q, col, mode="brique", prof=0.0, uv=None):
        """Maçonnerie : Q (n, k, 2) en (a, z), prof scalaire ou (n, k)."""
        Q = np.asarray(Q, float)
        if Q.ndim == 2:
            Q = Q[None]
        if not len(Q):
            return
        prof = np.broadcast_to(np.asarray(prof, float), Q.shape[:2])
        a = Q[..., 0] + prof
        a = a - np.floor(a.min(1, keepdims=True) / 4.4 - 0.002) * 4.4
        if uv is None:
            uv = np.stack([a, Q[..., 1] + 2.0], -1)
        uv = np.array(uv, float)
        uv[..., 0] = (uv[..., 0] + 0.05) * (1 if mode == "brique" else -1)
        uv[..., 1] = np.maximum(uv[..., 1], 0.05)                       # une fondation profonde ne doit pas passer en mode ardoise
        s.M.faces(B, P(Q[..., 0], Q[..., 1], prof), col, uv)

    def massif(s, x0, x1, y0, y1, z0, z1, col, mode="brique"):
        for f, a0, a1 in (("av", x0, x1), ("ar", -x1, -x0), ("d", y0, y1), ("g", -y1, -y0)):
            s.mac(s.face(f, x0, x1, y0, y1), [(a0, z0), (a1, z0), (a1, z1), (a0, z1)], col, mode)
        s.b("voie_pierre", x0, x1, y0, y1, z0, z1, np.asarray(col) * 0.8, "Z")

    def b(s, mat, x0, x1, y0, y1, z0, z1, col, faces="xXyYzZ"):
        s.L.boite(s.M, mat, (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, x1 - x0, y1 - y0, z1 - z0, col, faces)

    def col(s, x0, x1, y0, y1, z0, z1):
        s.L.boite(s.Mc, "voie_collision", (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, x1 - x0, y1 - y0, z1 - z0, (1, 0, 1))

    def col_pente(s, pts):
        P = s.w(pts)
        if np.cross(P[1] - P[0], P[3] - P[0])[2] < 0:
            P = P[::-1]
        s.Mc.faces("voie_collision", P[None], (1, 0, 1))

    def cyl(s, mat, p0, p1, r0, r1=None, n=8, col=C["fonte"], bouts="", cb=None):
        s.M.cylindre(mat, s.L(*p0), s.L(*p1), r0, r1, n, col, bouts, cb)

    def barre(s, mat, p0, p1, larg, ep, col, faces="yYzZ"):
        s.M.poutre(mat, s.L(*p0), s.L(*p1), larg, ep, col, faces)

    def pan(s, P, a0, a1, z0, z1, prof, col, mat="voie_peinture"):
        """Simple rectangle peint sur une façade."""
        s.M.faces(mat, P(np.array((a0, a1, a1, a0)), np.array((z0, z0, z1, z1)), prof)[None], col)

    def baton(s, P, a0, a1, z0, z1, av, ar, col, mat="voie_peinture", bouts=False):
        """Pièce rapportée : face et deux chants longs (les quatre avec bouts)."""
        col = np.asarray(col, float)
        p = lambda a, z, q: P(np.array(a), np.array(z), np.array(q))
        F = [p((a0, a1, a1, a0), (z0, z0, z1, z1), (av,) * 4)]
        debout = z1 - z0 > a1 - a0
        if debout or bouts:
            F += [p((a0,) * 4, (z0, z0, z1, z1), (ar, av, av, ar)), p((a1,) * 4, (z0, z0, z1, z1), (av, ar, ar, av))]
        if not debout or bouts:
            F += [p((a0, a1, a1, a0), (z1,) * 4, (av, av, ar, ar)), p((a0, a1, a1, a0), (z0,) * 4, (ar, ar, av, av))]
        s.M.faces(mat, np.array(F), np.array([col] + [col * 0.88] * (len(F) - 1)))

    def lettres(s, texte, centre, droite, haut, taille, col, mat="voie_peinture", gras=0.17, largeur=None, cale="c"):
        """Inscription peinte, posée à plat : centre (monde), axes de la plaque."""
        droite, haut = (np.asarray(v, float) / np.linalg.norm(v) for v in (droite, haut))
        L = sum(avance(c) for c in texte) * taille
        kx = min(1.0, largeur / L) if largeur else 1.0
        x = {"c": -L / 2, "g": 0.0, "d": -L}[cale] * kx
        F = []
        for c in texte:
            for pts in LETTRES.get(c, []):
                q = np.array(pts, float)
                q[:, 0] = x + (0.18 if c in FINES else q[:, 0] / 4 * 0.62 + 0.12) * taille * kx + ((q[:, 0] - 2) / 4 * 0.62 * taille * kx if c == "1" else 0)
                q[:, 1] = (q[:, 1] / 6 - 0.5) * taille
                for a, b in zip(q[:-1], q[1:]):
                    d = b - a
                    d = d / max(np.hypot(*d), 1e-6)
                    m = np.array((-d[1], d[0])) * gras * taille / 2
                    e = d * gras * taille * 0.35
                    F.append([a - e - m, b + e - m, b + e + m, a - e + m])
            x += avance(c) * taille * kx
        F = np.array(F)
        s.M.faces(mat, np.asarray(centre, float) + F[..., :1] * droite + F[..., 1:] * haut, col)

    def ecrit(s, P, texte, a, z, prof, taille, col, **k):
        o = P(a, z, prof)
        s.lettres(texte, o, P(a + 1.0, z, prof) - o, UP, taille, col, **k)

    # ------------------------------------------------ murs et baies
    @staticmethod
    def baie(a, l, z, h, arc=0.0):
        """Ouverture : axe, largeur, appui, hauteur à la clef ; arc = flèche du cintre (0 : linteau droit)."""
        return {"a": a, "l": l, "z": z, "h": h, "arc": arc, "zs": z + h - arc, "zc": z + h + (0.03 if arc else 0.0)}

    @staticmethod
    def cintre(b, n=10, plus=0.0):
        t = np.linspace(math.pi, 0, n + 1)
        return np.stack([b["a"] + (b["l"] / 2 + plus) * np.cos(t), b["zs"] + (b["arc"] + plus) * np.sin(t)], 1)

    def mur(s, P, a0, a1, z0, z1, baies, col, mode="brique", ep=0.32, tableaux=True, n=12):
        xs = sorted({a0, a1} | {b["a"] + k * b["l"] / 2 for b in baies for k in (-1, 1)})
        Q = []
        for g, d in zip(xs[:-1], xs[1:]):
            m, z = (g + d) / 2, z0
            for b in sorted((b for b in baies if abs(m - b["a"]) < b["l"] / 2), key=lambda b: b["z"]):
                if b["z"] > z + 1e-3:
                    Q.append([(g, z), (d, z), (d, b["z"]), (g, b["z"])])
                z = b["zc"]
            if z1 > z + 1e-3:
                Q.append([(g, z), (d, z), (d, z1), (g, z1)])
        for b in baies:
            if b["arc"]:
                c = s.cintre(b, n)
                Q += [[p, q, (q[0], b["zc"]), (p[0], b["zc"])] for p, q in zip(c[:-1], c[1:])]
        s.mac(P, Q, col, mode)
        if not tableaux:
            return
        for b in baies:
            g, d, z, zs = b["a"] - b["l"] / 2, b["a"] + b["l"] / 2, b["z"], b["zs"]
            T = [[(g, z), (g, z), (g, zs), (g, zs)], [(d, z), (d, z), (d, zs), (d, zs)]]
            D = [(0, -ep, -ep, 0), (-ep, 0, 0, -ep)]
            c = s.cintre(b, n) if b["arc"] else np.array([(g, zs), (d, zs)])
            T += [[q, p, p, q] for p, q in zip(c[:-1], c[1:])]
            D += [(0, 0, -ep, -ep)] * (len(c) - 1)
            T, D = np.array(T, float), np.array(D, float)
            lon = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]) + zs + 2.0
            uv = np.stack([D + ep, T[..., 1] + 2.0], -1)
            uv[2:, :, 1] = np.stack([lon[1:], lon[:-1], lon[:-1], lon[1:]], 1)
            s.mac(P, T, np.asarray(col) * 0.92, mode, D, uv)

    def anneau(s, P, b, larg, av, ar, col, n=8, mat="voie_peinture", mode=None, dedans=0.0, chants="ie"):
        """Bande qui suit le cintre d'une baie : face, chant intérieur, chant extérieur."""
        i, e = s.cintre(b, n, dedans), s.cintre(b, n, dedans + larg)
        F, D = [[i[k], i[k + 1], e[k + 1], e[k]] for k in range(n)], [(av,) * 4] * n
        if "i" in chants:
            F += [[i[k + 1], i[k], i[k], i[k + 1]] for k in range(n)]
            D += [(av, av, ar, ar)] * n
        if "e" in chants:
            F += [[e[k], e[k + 1], e[k + 1], e[k]] for k in range(n)]
            D += [(av, av, ar, ar)] * n
        F, D = np.array(F), np.array(D, float)
        if mode:
            s.mac(P, F, col, mode, D)
        else:
            s.M.faces(mat, P(F[..., 0], F[..., 1], D), col)

    def bandeau(s, P, a0, a1, z0, z1, av, col, baies=(), mode=None, mat="voie_pierre"):
        """Bande horizontale en saillie, interrompue par les baies."""
        vides = sorted((b["a"] - b["l"] / 2, b["a"] + b["l"] / 2) for b in baies if b["z"] < z1 - 0.01 and b["zc"] > z0 + 0.01)
        a, bouts = a0, []
        for g, d in vides:
            bouts.append((a, g))
            a = d
        for g, d in bouts + [(a, a1)]:
            if d - g < 0.05:
                continue
            if mode:
                s.mac(P, [[(g, z0), (d, z0), (d, z1), (g, z1)]], col, mode, av)
                s.mac(P, [[(g, z1), (d, z1), (d, z1), (g, z1)], [(g, z0), (d, z0), (d, z0), (g, z0)], [(g, z0), (g, z0), (g, z1), (g, z1)],
                          [(d, z0), (d, z0), (d, z1), (d, z1)]], np.asarray(col) * 0.9, mode,
                      np.array([(av, av, 0, 0), (0, 0, av, av), (0, av, av, 0), (av, 0, 0, av)]))
            else:
                s.baton(P, g, d, z0, z1, av, 0.0, col, mat, True)

    def fenetre(s, P, b, genre="fenetre", store=None, retrait=0.2):
        """Châssis dans une baie déjà percée : vitres sombres, petits bois, imposte en éventail, encadrement mouluré.
        genre : fenetre, porte (vitres peintes) ou salle (porte sans vitre peinte : on voit la salle)."""
        a, l, z, zs, r = b["a"], b["l"], b["z"], b["zs"], -retrait
        g, d = a - l / 2, a + l / 2
        cadre = np.asarray(C["boiserie"]) * s.rng.uniform(0.92, 1.05)
        vert = np.asarray(C["volet"])
        bas = z
        if genre != "fenetre":
            bas = z + 0.85
            for x0, x1 in ((g + 0.08, a - 0.015), (a + 0.015, d - 0.08)):
                s.baton(P, x0, x1, z + 0.02, bas, r + 0.02, r - 0.03, vert, bouts=True)
                s.baton(P, x0 + 0.14, x1 - 0.14, z + 0.2, bas - 0.12, r + 0.035, r + 0.02, vert * 1.6, bouts=True)
                for u in (x0 + 0.05, x1 - 0.05):
                    s.baton(P, u - 0.05, u + 0.05, bas, zs - 0.05, r + 0.02, r - 0.03, vert)
                s.baton(P, x0, x1, zs - 0.16, zs - 0.05, r + 0.02, r - 0.03, vert)
                s.baton(P, x0, x1, (bas + zs) / 2 - 0.02, (bas + zs) / 2 + 0.02, r + 0.01, r - 0.02, vert)
            s.baton(P, a + 0.05, a + 0.09, z + 0.95, z + 1.25, r + 0.07, r + 0.02, C["laiton"], "voie_metal", True)
        if genre != "salle":
            v = np.asarray(C["nuit"])
            s.pan(P, g, d, bas, zs, r - 0.03, v, "voie_glace")
            if store:                                                  # store de toile baissé en partie derrière la vitre
                s.pan(P, g + 0.05, d - 0.05, zs - (zs - bas) * store, zs, r - 0.022, s.ton(C["store"], 0.2) * 0.5, "voie_glace")
            if b["arc"]:
                c = s.cintre(b, 12)
                T = np.stack([np.tile((a, zs), (12, 1)), c[1:], c[:-1]], 1)
                s.M.faces("voie_glace", P(T[..., 0], T[..., 1], r - 0.03), v * 1.25)
        for x in (g + 0.045, d - 0.045):
            s.baton(P, x - 0.045, x + 0.045, z, zs, r + 0.05, r - 0.03, cadre)
        s.baton(P, g, d, zs - 0.05, zs + 0.06, r + 0.06, r - 0.03, cadre)
        if genre == "fenetre":
            s.baton(P, g, d, z, z + 0.09, r + 0.05, r - 0.03, cadre)
            s.baton(P, a - 0.03, a + 0.03, z, zs, r + 0.02, r - 0.03, cadre)
            zm = (z + zs) / 2
            s.baton(P, g, d, zm - 0.035, zm + 0.035, r + 0.04, r - 0.03, cadre)
            for zz in (z + (zs - z) * 0.25, z + (zs - z) * 0.75):
                s.pan(P, g, d, zz - 0.012, zz + 0.012, r - 0.01, cadre)
        if b["arc"]:
            s.anneau(P, b, 0.08, r + 0.05, r - 0.03, cadre, 12, dedans=-0.08, chants="i")
            for t in (math.pi / 4, math.pi / 2, 3 * math.pi / 4):       # rayons de l'imposte
                u = np.array((math.cos(t) * l / 2, math.sin(t) * b["arc"]))
                m = np.array((-math.sin(t), math.cos(t))) * 0.017
                o = np.array((a, zs))
                q = np.array([o - m + u * 0.12, o - m + u * 0.95, o + m + u * 0.95, o + m + u * 0.12])
                s.M.faces("voie_peinture", P(q[:, 0], q[:, 1], r)[None], cadre)
        m = C["moulure"]                                               # encadrement de crépi, clef de pierre, appui
        if b["arc"]:
            s.anneau(P, b, 0.2, 0.05, 0.0, m, 12, mode="crepi", chants="")
            s.clef(P, b, 0.1, 0.15, 0.33, 0.11)
        for x in (g - 0.1, d + 0.1):
            s.bandeau(P, x - 0.1, x + 0.1, 0.0 if z < 0.55 else z, zs, 0.05, m, mode="crepi")
        if genre == "fenetre":
            s.baton(P, g - 0.18, d + 0.18, z - 0.13, z, 0.14, -retrait, s.ton(COUL["pierre_claire"]), "voie_pierre", True)

    def clef(s, P, b, bas, haut, h, av):
        a, k = b["a"], b["zs"] + b["arc"]
        vg.prisme(s.M, "voie_pierre", [(a - bas, k - 0.04), (a + bas, k - 0.04), (a + haut, k + h), (a - haut, k + h)], P, av, 0.0, s.ton(COUL["pierre_claire"]))

    def volets(s, P, b, larg=None):
        """Persiennes ouvertes, rabattues contre le mur."""
        larg = larg or b["l"] / 2
        z0, z1 = b["z"] + 0.03, b["zs"] + b["arc"] * 0.35
        n = max(4, int((z1 - z0) / 0.2))
        z = np.linspace(z0 + 0.1, z1 - 0.1, n + 1)
        for k in (-1, 1):
            c = b["a"] + k * (b["l"] / 2 + 0.22 + larg / 2)
            g, d, col = c - larg / 2, c + larg / 2, s.ton(C["volet"], 0.15)
            s.baton(P, g, d, z0, z1, 0.075, 0.02, col, bouts=True)
            for i in range(n):
                if i != n // 2:
                    q = P(np.array((g + 0.07, d - 0.07, d - 0.07, g + 0.07)), np.array((z[i], z[i], z[i + 1] - 0.03, z[i + 1] - 0.03)), np.array((0.11, 0.11, 0.078, 0.078)))
                    s.M.faces("voie_peinture", q[None], col * 1.7)

    # ------------------------------------------------ toits
    def versant(s, o, ds, dt, T, smin, smax, col=C["ardoise"], coupes=(), rang=0.3, dessous=0.1):
        """Pan d'ardoise par rangs qui se recouvrent. o : égout (local), ds : le long de l'égout, dt : vers le faîte (unitaires)."""
        o, ds, dt = (np.asarray(v, float) for v in (o, ds, dt))
        n = np.cross(ds, dt)
        n = n if n[2] > 0 else -n
        t = np.unique(np.concatenate([np.linspace(0, T, max(2, int(round(T / rang)) + 1)), [c for c in coupes if 0 < c < T]]).round(5))
        F, U, cols = [], [], []
        nord = (s.w(n) - s.w((0, 0, 0)))[1] > 0.2                     # la mousse tient sur le versant à l'ombre
        for t0, t1 in zip(t[:-1], t[1:]):
            (a0, b0), (a1, b1) = ((g, d) if d - g > 0.04 else ((g + d) / 2 - 0.02, (g + d) / 2 + 0.02) for g, d in ((smin(t0), smax(t0)), (smin(t1), smax(t1))))
            nb, base = max(1, int(round((b0 - a0) / 2.6))), t0 % 5.4
            x = np.linspace(0, 1, nb + 1)
            x[1:-1] += s.rng.uniform(-0.3, 0.3, nb - 1) / nb
            for f, h in zip(x[:-1], x[1:]):                              # chaque rang change de teinte tous les deux ou trois mètres
                g0, d0, g1, d1 = a0 + (b0 - a0) * f, a0 + (b0 - a0) * h, a1 + (b1 - a1) * f, a1 + (b1 - a1) * h
                c = s.ton(col, 0.2) * (1.0, s.rng.uniform(0.95, 1.05), s.rng.uniform(0.86, 1.12))
                m = s.rng.uniform() * (0.75 if nord else 0.24) * (1.15 - t0 / T)
                c = c * (1 - m) + np.array((0.066, 0.082, 0.034)) * m
                for p, k in (([(g0, t0, 0.026), (d0, t0, 0.026), (d1, t1, 0.002), (g1, t1, 0.002)], 1.0),
                             ([(g0, t0, 0.0), (d0, t0, 0.0), (d0, t0, 0.026), (g0, t0, 0.026)], 0.45)):
                    F.append([o + ds * a + dt * b + n * e for a, b, e in p])
                    a = np.array([v[0] for v in p])
                    U.append(np.stack([a - math.floor(a.min() / 4.4) * 4.4 + 0.05, -(base + np.array([v[1] for v in p]) - t0) - 0.05], 1))
                    cols.append(c * k)
        s.quads(B, F, np.array(cols), n - dt * 0.1, np.array(U))
        if dessous:
            q = [(smin(0), 0), (smax(0), 0)] + [(smax(c), c) for c in coupes] + [(smax(T), T), (smin(T), T)]
            P = np.array([o + ds * a + dt * b - n * dessous for a, b in q])
            c = P.mean(0)
            s.quads("voie_bois", [[c, P[i], P[(i + 1) % len(P)]] for i in range(len(P)) if np.linalg.norm(P[i] - P[(i + 1) % len(P)]) > 0.01],
                    np.asarray(COUL["planche"]) * 0.6, -n)

    def faitieres(s, p0, p1, pas=0.6, r=0.13, col=C["faite"]):
        """Tuiles rondes sur un faîte ou un arêtier, chacune un peu soulevée sur la suivante."""
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
        lon = np.linalg.norm(p1 - p0)
        d = (p1 - p0) / lon
        x = np.cross(d, UP)
        x /= np.linalg.norm(x)
        z = np.cross(x, d)
        t = np.radians((-25, 45, 135, 205))
        n = max(1, int(round(lon / pas)))
        F, c, V = [], [], []
        for i in range(n):
            a, b = p0 + d * lon * i / n, p0 + d * (lon * (i + 1) / n + 0.03)
            A = [a + (x * math.cos(u) + z * math.sin(u)) * r * 1.12 + z * 0.01 for u in t]
            E = [b + (x * math.cos(u) + z * math.sin(u)) * r * 0.92 for u in t]
            k = s.ton(col, 0.3)
            for j in range(3):
                q = np.array([A[j], A[j + 1], E[j + 1], E[j]])
                u = (t[j] + t[j + 1]) / 2
                if np.dot(np.cross(q[1] - q[0], q[3] - q[0]), x * math.cos(u) + z * math.sin(u)) < 0:
                    q = q[::-1]
                F.append(q)
                c.append(k)
        s.quads("voie_pierre", F, np.array(c))

    def console(s, P, a, z, long, haut, col=C["boiserie"], larg=0.1):
        """Corbeau de bois découpé sous un débord : z = dessous du toit."""
        p = np.array([(0, 0), (long, 0), (long, -0.09), (long * 0.72, -0.13), (long * 0.34, -haut * 0.42), (0.11, -haut), (0, -haut)])
        g, d = (P(np.full(7, a + k * larg / 2), z + p[:, 1], p[:, 0]) for k in (-1, 1))
        T = [(0, 1, 2, 3), (0, 3, 4, 4), (0, 4, 5, 6)]
        F = [d[list(t)] for t in T] + [g[list(t)[::-1]] for t in T] + [np.array((g[i + 1], d[i + 1], d[i], g[i])) for i in range(1, 5)]
        s.M.faces("voie_peinture", np.array(F), col)

    def gouttiere(s, p0, p1):
        s.cyl("voie_metal", p0, p1, 0.075, 0.075, 6, C["cuivre"], "ab")

    def descente(s, x, y, z1, z0=-0.5):
        s.cyl("voie_metal", (x, y, z0), (x, y, z1), 0.05, 0.05, 6, C["cuivre"])
        for z in np.arange(z0 + .4, z1, 1.3):
            s.b("voie_metal", x - 0.075, x + 0.075, y - 0.075, y + 0.075, z, z + 0.05, COUL["fer"], "xXyY")

    # ------------------------------------------------ quai
    def quai(s):
        rng, L = s.rng, s.L
        bas = min(L.sol(x, y) for x in np.linspace(-X_QUAI, X_QUAI, 13) for y in (Y_NEZ, 5.0, Y_QUAI)) - 0.5
        s.bas = bas = min(bas, -1.3)
        P = s.face("av", -X_QUAI, X_QUAI, Y_NEZ, Y_QUAI)
        sombre = np.asarray(C["brique"]) * 0.7
        for a in np.arange(-X_QUAI, X_QUAI - 0.1, 4.0):                              # mur de quai en brique, bordure de granit usée
            s.mac(P, [(a, bas), (a + 4, bas), (a + 4, -0.18), (a, -0.18)], s.ton(sombre))
        for a in np.arange(-X_QUAI, X_QUAI - 0.1, 1.5):
            c, e = s.ton(C["dalle"], 0.12), rng.uniform(0, 0.012)
            p = [(Y_NEZ - .06, -.18), (Y_NEZ - .06, -.03), (Y_NEZ - .02, e), (Y_NEZ + .55, e)]
            s.quads("voie_pierre", [[(a + .006, *u), (a + 1.494, *u), (a + 1.494, *v), (a + .006, *v)] for u, v in zip(p[:-1], p[1:])], np.array([c * .8, c * 1.15, c]))
        s.quads("voie_peinture", [[(a, Y_NEZ + .62, .006), (a + 3.94, Y_NEZ + .62, .006), (a + 3.94, Y_NEZ + .72, .006), (a, Y_NEZ + .72, .006)]
                                  for a in np.arange(-X_QUAI, X_QUAI - .1, 4.0) if rng.uniform() > .12], np.asarray(C["papier"]) * .8)
        F, U, K = [], [], []
        yy = np.linspace(Y_NEZ + 0.55, Y_QUAI, 5)
        for a in np.arange(-X_QUAI, X_QUAI - .1, 2.0):                                # pavage de brique à plat, par carreaux de teinte inégale
            for y, y2 in zip(yy[:-1], yy[1:]):
                if a < -30.1 and y > 6.1:
                    continue
                F.append([(a, y, 0), (a + 2, y, 0), (a + 2, y2, 0), (a, y2, 0)])
                U.append([(.01, y), (2.01, y), (2.01, y2), (.01, y2)])
                K.append(s.ton(C["pave"], .1))
        s.quads(B, F, np.array(K), UP, np.array(U))
        s.y_bout = yb = yy[2]                                                          # profondeur du quai découvert, à gauche
        for f, X, a0, a1 in (("g", -X_QUAI, -yb, -Y_NEZ), ("d", X_QUAI, Y_NEZ, Y_QUAI), ("g", -30.0, -Y_QUAI, -yb)):
            s.mac(s.face(f, X, X, 0, 0), [(a0, bas), (a1, bas), (a1, 0), (a0, 0)], sombre)
        s.mac(s.face("ar", 0, 0, 0, yb), [(30, bas), (36, bas), (36, 0), (30, 0)], sombre)
        s.mac(s.face("ar", 0, 0, 0, Y_QUAI), [[(XW, bas), (30, bas), (30, 0), (XW, 0)], [(-X_QUAI, bas), (-XW, bas), (-XW, 0), (-X_QUAI, 0)]], sombre)
        # marches au bout gauche, rampe au bout droit
        for k in range(4):
            z, x = -0.16 * (k + 1), -X_QUAI - .32 * k
            s.b("voie_pierre", x - .34, x, Y_NEZ + .3, yb - .2, z - .5, z, s.ton(C["dalle"]), "xyYZ")
        zf = min(L.sol(X_QUAI + 6, 5), -.4)
        F = [[(X_QUAI + 1.5 * k, Y_NEZ + .3, zf * k / 4), (X_QUAI + 1.5 * (k + 1), Y_NEZ + .3, zf * (k + 1) / 4), (X_QUAI + 1.5 * (k + 1), 8, zf * (k + 1) / 4),
              (X_QUAI + 1.5 * k, 8, zf * k / 4)] for k in range(4)]
        s.quads(B, F, np.array([s.ton(C["pave"]) for _ in F]), UP, np.array([[(q[0] - 30, q[1]) for q in f] for f in F]))
        s.murets(X_QUAI, X_QUAI + 6, 0, zf, (Y_NEZ + .3, 8.0), bas)
        s.col(-30, X_QUAI, Y_NEZ, Y_QUAI, bas, 0)
        s.col(-X_QUAI, -30, Y_NEZ, yb, bas, 0)
        s.col_pente([(X_QUAI, Y_NEZ, 0), (X_QUAI + 6.2, Y_NEZ, zf - .03), (X_QUAI + 6.2, 8.1, zf - .03), (X_QUAI, 8.1, 0)])
        zg = min(L.sol(-X_QUAI - 1.5, 4), -.6)
        s.col_pente([(-X_QUAI, Y_NEZ, 0), (-X_QUAI - 1.6, Y_NEZ, zg), (-X_QUAI - 1.6, yb, zg), (-X_QUAI, yb, 0)])

    def murets(s, xa, xb, za, zb, ys, bas):
        """Joues de pierre d'une rampe."""
        for y in ys:
            for v in (-1, 1):
                s.quads("voie_pierre", [[(xa, y + v * .12, za + .13), (xb, y + v * .12, zb + .13), (xb, y + v * .12, bas), (xa, y + v * .12, bas)]], C["dalle"], (0, v, 0))
            s.quads("voie_pierre", [[(xa, y - .12, za + .13), (xb, y - .12, zb + .13), (xb, y + .12, zb + .13), (xa, y + .12, za + .13)]], C["dalle"], UP)
            s.quads("voie_pierre", [[(xb, y - .12, bas), (xb, y + .12, bas), (xb, y + .12, zb + .13), (xb, y - .12, zb + .13)]], C["dalle"], (xb - xa, 0, 0))

    # ------------------------------------------------ bâtiment
    def murs(s):
        br, cr, mo, socle, b, rng = C["brique"], C["crepi"], C["moulure"], s.ton(COUL["pierre"], .05), s.baie, s.rng
        s.portes = [b(a, 1.9, 0, 3.55, .95) for a in (-3.4, 0, 3.4)]
        # corps central, rez-de-chaussée (brique) et étage (crépi)
        for f in ("av", "ar"):
            P = s.face(f, -XC, XC, YA, YB)
            autres = [b(-6.75, 1.5, 1.0, 2.0)] if f == "av" else [b(a, 1.4, .8, 2.75, .7) for a in (-6.8, 6.8)]
            s.mur(P, -XC, XC, -.05, ZT, s.portes + autres, s.ton(br, .04))
            for q in s.portes:
                s.fenetre(P, q, "salle")
            for q in autres:
                if q["arc"]:
                    s.fenetre(P, q, store=rng.uniform(.2, .5))
                else:
                    s.guichet(P, q)
            s.bandeau(P, -XC, XC, 0, .55, .07, socle, s.portes)
            s.bandeau(P, -XC - .12, XC + .12, ZT - .05, ZT + .3, .12, mo, mode="crepi")
            haut = [b(a, 1.25, ZT + .75, 2.35, .3) for a in (-6.3, 6.3)]
            s.mur(P, -XC, XC, ZT, ZC, haut, s.ton(cr, .04), "crepi")
            for q in haut:
                s.fenetre(P, q, store=rng.uniform(.2, .7))
                s.volets(P, q)
            for a in np.arange(-XC + .45, XC, 1.086):                     # corniche à consoles
                if abs(a) > AVC + .2:
                    s.console(P, a, ZC - .02, .95, .62)
            for g, d in ((-XC, -AVC), (AVC, XC)):
                s.bandeau(P, g, d, 7.92, 8.0, .07, mo, mode="crepi")
            s.avant_corps(f)
            for a in (-XC, XC):                                          # chaînes d'angle
                for i, z in enumerate(np.arange(.6, 7.8, .45)):
                    if not ZT - .5 < z < ZT + .3 and (f == "av" or z > ZT):       # côté ville, le porche cache le bas
                        l = .62 if i % 2 else .4
                        g, d = (a, a + l) if a < 0 else (a - l, a)
                        s.baton(P, g, d, z + .012, z + .438, .045, 0, s.ton(mo, .07), "voie_suie", True)
        for f, a0, a1 in (("d", YA, YB), ("g", -YB, -YA)):
            P = s.face(f, -XC, XC, YA, YB)
            s.mur(P, a0, a1, -.05, 4.4, [], s.ton(br, .04))
            s.mur(P, a0, a1, 4.4, ZC, [], s.ton(cr, .04), "crepi")
            s.bandeau(P, a0, a1, 0, .55, .07, socle)
            s.bandeau(P, a0, a1, 7.92, 8.0, .07, mo, mode="crepi")
            for a in np.arange(a0 + .45, a1, .95):
                s.console(P, a, ZC - .02, .95, .62)
        # ailes
        for sx in (-1, 1):
            x0, x1 = (XC, XW) if sx > 0 else (-XW, -XC)
            c = [sx * (XC + 1.625 + 3.25 * k) for k in range(4)]
            F = lambda a: b(a, 1.3, .8, 2.75, .65)
            P = s.face("av", x0, x1, YWA, YWB)
            if sx > 0:                                                    # à droite, la porte des bagages ; à gauche, la salle d'attente et le télégraphe
                q = [F(c[0]), F(c[1]), b(c[2] + .1, 2.2, 0, 3.0), F(c[3] + .1)]
            else:
                q = [b(c[0], 1.5, 0, 3.35, .75), b(c[1], 2.4, .85, 2.35), F(c[2]), F(c[3])]
            s.mur(P, x0, x1, -.05, ZW - .08, q, s.ton(br, .04))
            s.bandeau(P, x0, x1, 0, .55, .07, socle, q)
            for f in q:
                if f["arc"]:
                    s.fenetre(P, f, "porte" if f["z"] == 0 else "fenetre", store=rng.uniform(.15, .6))
                elif f["l"] > 2.3:
                    s.telegraphe(P, f)
                else:
                    s.porte_bagages(P, f)
            P = s.face("ar", x0, x1, YWA, YWB)
            q = [b(-a, 1.35, 0, 3.35, .675) if i == 1 else b(-a, 1.35, .7, 2.75, .675) for i, a in enumerate(c)]
            s.mur(P, -x1, -x0, -.05, ZW - .1, q, s.ton(br, .04))
            s.bandeau(P, -x1, -x0, 0, .5, .07, socle, q)
            for i, f in enumerate(q):
                s.fenetre(P, f, "porte" if i == 1 else "fenetre", store=rng.uniform(.15, .6))
            P = s.face("d" if sx > 0 else "g", -XW, XW, YWA, YWB)
            a0, a1 = (YWA, YWB) if sx > 0 else (-YWB, -YWA)
            q = [F((a0 + a1) / 2 + k * 2.6) for k in (-1, 1)]
            s.mur(P, a0, a1, -.05, ZW - .08, q, s.ton(br, .04))
            s.bandeau(P, a0, a1, 0, .55, .07, socle, q)
            for k in q:
                s.fenetre(P, k, store=rng.uniform(.15, .6))
                s.volets(P, k, .5)
            s.bandeau(P, a0, a1, 4.28, 4.38, .06, mo, mode="crepi")
            for a in np.arange(a0 + .4, a1, 1.0):
                s.console(P, a, 4.8, .75, .42)
        s.soubassement()
        s.col(-XC, XC, YA, YB, -1, 9)
        s.col(-XW, XW, YWA, YWB, -1, 5)

    def soubassement(s):
        """Mur de cave sous les pignons et l'arcade : il descend toujours sous le terrain, avec une assise de pierre et des soupiraux."""
        L = s.L
        s.bas = bas = min([s.bas] + [L.sol(x, y) - .5 for x in np.linspace(-XW - 1, XW + 1, 9) for y in np.linspace(Y_QUAI, YP + 1, 5)])
        c = np.asarray(C["brique"]) * .72
        for f, a0, a1 in (("d", Y_QUAI, YL + .3), ("g", -YL - .3, -Y_QUAI)):
            P = s.face(f, -XW, XW, 0, 0)
            s.mac(P, [(a0, bas), (a1, bas), (a1, -.05), (a0, -.05)], s.ton(c, .04))
            for a in np.linspace(a0, a1, 7)[:-1]:
                s.baton(P, a + .006, a + (a1 - a0) / 6 - .006, -.24, -.04, .05, 0, s.ton(COUL["pierre"], .1), "voie_pierre", True)
            for a in ((a0 + a1) / 2 - 4.6, (a0 + a1) / 2 - 1.2):
                s.pan(P, a - .4, a + .4, -.56, -.28, .008, COUL["noir"])
                for k in range(5):
                    s.baton(P, a - .34 + k * .17 - .012, a - .34 + k * .17 + .012, -.56, -.28, .03, .008, C["fonte"], "voie_metal")

    def avant_corps(s, f):
        """Avant-corps de l'étage : triple baie, enseigne, fronton à volutes et horloge."""
        cr, mo, b = s.ton(C["crepi"], .03), C["moulure"], s.baie
        zb = ZT if f == "ar" else 4.35
        P = s.face(f, -AVC, AVC, YA - SAV, YB + SAV)
        q = [b(-2.15, 1.05, ZT + .35, 2.45, .3), b(0, 1.7, ZT + .35, 2.75, .5), b(2.15, 1.05, ZT + .35, 2.45, .3)]
        s.mur(P, -AVC, AVC, zb, ZC, q, cr, "crepi")
        for k in q:
            s.fenetre(P, k, "porte", store=.45)
        y0, y1 = (YB, YB + SAV) if f == "ar" else (YA - SAV, YA)
        for x, fx, a0, a1 in ((-AVC, "g", -y1, -y0), (AVC, "d", y0, y1)):
            s.mac(s.face(fx, -AVC, AVC, 0, 0), [(a0, zb), (a1, zb), (a1, 9.0), (a0, 9.0)], cr, "crepi")
        for a in (-AVC + .28, -1.23, 1.23, AVC - .28):                     # pilastres et chapiteaux
            s.baton(P, a - .2, a + .2, zb + .05, 8.05, .08, 0, mo, "voie_suie")
            s.baton(P, a - .26, a + .26, 7.93, 8.08, .13, 0, mo, "voie_suie", True)
            s.baton(P, a - .25, a + .25, zb + .05, ZT + .35, .12, 0, mo, "voie_suie", True)
        s.bandeau(P, -AVC - .1, AVC + .1, 8.08, 8.2, .16, mo, mode="crepi")
        s.bandeau(P, -AVC - .2, AVC + .2, 8.92, 9.08, .26, mo, mode="crepi")
        s.mac(P, [(-AVC, 8.2), (AVC, 8.2), (AVC, 8.92), (-AVC, 8.92)], np.asarray(C["volet"]) * .9, "crepi", .05)
        o = P(0, 8.56, .06)
        s.M.texte("NEW ORLEANS", o, P(1, 8.56, .06) - o, UP, .62, C["moulure"], largeur=2 * AVC - .9)
        # fronton : contour de droite, puis son reflet
        d = [(3.9, 9.0), (3.9, 9.55), (3.62, 9.7), (3.2, 9.78), (2.86, 10.02), (2.62, 10.4), (2.42, 10.95), (2.05, 11.3), (1.75, 11.42), (1.75, 11.72)]
        d += [(1.75 * math.cos(t), 11.72 + 1.05 * math.sin(t)) for t in np.linspace(0, math.pi / 2, 6)[1:]]
        c = np.array(d + [(-x, z) for x, z in d[-2::-1]])
        n, ep = len(c), .42
        o = np.tile((0.0, 10.2), (n - 1, 1))
        s.mac(P, np.concatenate([np.stack([o, c[:-1], c[1:]], 1), [[(-3.9, 9.0), (3.9, 9.0), (0, 10.2)]]]), cr, "crepi")
        s.mac(P, np.stack([o, c[1:], c[:-1]], 1), cr * .9, "crepi", -ep)
        for g, h in zip(c[1:], c[:-1]):                                     # couronnement de pierre
            m = np.array((-(h - g)[1], (h - g)[0]))
            m = m / np.linalg.norm(m) * .13
            dos = -ep - .06
            for q, pr in (([g, h, h + m, g + m], (.1,) * 4), ([g + m, h + m, h + m, g + m], (.1, .1, dos, dos)), ([h, g, g + m, h + m], (dos,) * 4), ([h, g, g, h], (.1, .1, 0, 0))):
                q = np.array(q)
                s.M.faces("voie_suie", P(q[:, 0], q[:, 1], np.array(pr))[None], np.asarray(mo) * s.rng.uniform(.82, 1.0))
        for x in (-3.55, 3.55):                                               # pots à feu
            for z0, z1, r0, r1 in ((9.72, 9.86, .2, .2), (9.86, 10.02, .1, .08), (10.02, 10.3, .1, .25), (10.3, 10.42, .25, .2), (10.42, 10.75, .13, .02)):
                s.M.cylindre("voie_suie", P(x, z0, -.2), P(x, z1, -.2), r0, r1, 8, mo, "b" if z1 < 10.7 else "")
        s.horloge(P, 0, 10.55, .78, .05)
        # raccord au grand toit
        z1, h = ZC + PC * AVC, math.hypot(1, PC)
        ye, sy = (YB + DC - .3, -1) if f == "ar" else (YA - DC + .3, 1)
        for sx in (-1, 1):
            s.versant((sx * AVC, ye, ZC), (0, sy, 0), np.array((-sx, 0, PC)) / h, AVC * h, lambda t: 0, lambda t: max(t / h, .02), dessous=0)
        s.faitieres((0, ye, z1 + .03), (0, ye + sy * AVC, z1 + .03))

    def horloge(s, P, a, z, r, prof):
        n = 24 if r > .5 else 16
        t = np.linspace(0, 2 * math.pi, n + 1)
        u = np.stack([np.cos(t), np.sin(t)], 1)
        o, r1 = np.array((a, z)), r * 1.16
        F = np.array([[o + u[i] * r, o + u[i] * r1, o + u[i + 1] * r1, o + u[i + 1] * r] for i in range(n)])
        s.M.faces("voie_metal", P(F[..., 0], F[..., 1], prof + .1), np.asarray(C["laiton"]) * .8)
        F = np.array([[o + u[i] * r1] * 2 + [o + u[i + 1] * r1] * 2 for i in range(n)])
        s.M.faces("voie_metal", P(F[..., 0], F[..., 1], prof + np.array((.1, 0, 0, .1))), np.asarray(C["laiton"]) * .5)
        F = np.array([[o, o + u[i] * r, o + u[i + 1] * r] for i in range(n)])
        s.M.faces("voie_peinture", P(F[..., 0], F[..., 1], prof + .03), np.asarray(COUL["blanc"]) * .85)

        def trait(ang, r0, r1, e0, e1, p):
            v = np.array((math.sin(ang), math.cos(ang)))
            m = np.array((v[1], -v[0]))
            q = np.array([v * r0 + m * e0, v * r1 + m * e1, v * r1 - m * e1, v * r0 - m * e0]) * r
            s.M.faces("voie_peinture", P(a + q[:, 0], z + q[:, 1], prof + p)[None], COUL["noir"])
        for k in range(12):
            e = .045 if k % 3 else .07
            trait(k * math.pi / 6, .74, .92, e, e * 1.2, .036)
        trait(2 * math.pi * (10 + 8 / 60) / 12, -.12, .5, .05, .025, .042)     # 10 h 08
        trait(2 * math.pi * 8 / 60, -.15, .8, .035, .015, .048)

    def guichet(s, P, q):
        """Guichet ouvert sur le quai : tablette, grille de laiton, casier à billets au fond."""
        a, l, z, zc = q["a"], q["l"], q["z"], q["zc"]
        g, d = a - l / 2, a + l / 2
        s.pan(P, g, d, z, zc, -1.1, (.045, .030, .018), "voie_bois")
        F = [P(np.full(4, g), np.array((z, z, zc, zc)), np.array((-.32, -1.1, -1.1, -.32))), P(np.full(4, d), np.array((z, z, zc, zc)), np.array((-1.1, -.32, -.32, -1.1))),
             P(np.array((d, g, g, d)), np.full(4, zc), np.array((-.32, -.32, -1.1, -1.1)))]
        s.M.faces("voie_bois", np.array(F), (.05, .034, .02))
        for i in range(5):                                                   # casier
            for k in range(3):
                x = g + .12 + i * (l - .2) / 5
                s.pan(P, x, x + .2, z + .55 + k * .32, z + .8 + k * .32, -1.06, s.ton(C["papier"], .4) * .28)
        s.baton(P, g - .15, d + .15, z - .1, z, .3, -.9, s.ton(COUL["planche"]) * .8, "voie_bois", True)
        for x in np.linspace(g + .1, d - .1, 9):
            s.baton(P, x - .012, x + .012, z + (.32 if abs(x - a) < .24 else .02), zc - .02, -.1, -.115, C["laiton"], "voie_metal")
        for zz in (z + .34, z + 1.0, zc - .1):
            s.baton(P, g, d, zz - .02, zz + .02, -.09, -.12, C["laiton"], "voie_metal")
        for x0, x1, z0, z1 in ((g - .14, g, z, zc), (d, d + .14, z, zc), (g - .14, d + .14, zc, zc + .16)):
            s.baton(P, x0, x1, z0, z1, .06, 0, C["boiserie"], bouts=True)
        s.ecriteau(P, "TICKETS", a, zc + .42, 1.7, .4)

    def ecriteau(s, P, texte, a, z, l, h):
        s.baton(P, a - l / 2, a + l / 2, z - h / 2, z + h / 2, .06, 0, C["volet"], bouts=True)
        s.ecrit(P, texte, a, z, .066, h * .64, C["moulure"], largeur=l - .2)

    def telegraphe(s, P, q):
        """Bureau du télégraphe en avancée vitrée sur le quai : le chef de gare voit les deux bouts de la voie."""
        a, l, z1, e, c = q["a"], q["l"] / 2 + .25, 3.35, .85, .55
        pts = [(a - l, 0), (a - l + c, e), (a + l - c, e), (a + l, 0)]
        vert, bois = np.asarray(C["volet"]), C["boiserie"]
        for (x0, p0), (x1, p1) in zip(pts[:-1], pts[1:]):
            lon = math.hypot(x1 - x0, p1 - p0)
            tx, tp = (x1 - x0) / lon, (p1 - p0) / lon

            def Q(u, z, prof, x0=x0, p0=p0, tx=tx, tp=tp):
                u, z, prof = np.broadcast_arrays(np.asarray(u, float), np.asarray(z, float), np.asarray(prof, float))
                return P(x0 + tx * u - tp * prof, z, p0 + tp * u + tx * prof)
            s.pan(Q, 0, lon, 0, .95, 0, s.ton(vert))
            nb = 3 if lon > 1.5 else 1
            for k in range(nb):
                g, d = lon * k / nb + .07, lon * (k + 1) / nb - .07
                s.baton(Q, g + .06, d - .06, .18, .82, .03, 0, vert * 1.5, bouts=True)
                s.pan(Q, g, d, .95, 2.95, -.05, np.asarray(C["nuit"]) * 1.2, "voie_glace")
                s.pan(Q, g + .02, d - .02, 2.45, 2.95, -.045, np.asarray(C["store"]) * .5, "voie_glace")
                for zz in (1.6, 2.28):
                    s.baton(Q, g, d, zz - .02, zz + .02, 0, -.05, bois)
            for k in range(nb + 1):
                u = lon * k / nb
                s.baton(Q, max(u - .07, 0), min(u + .07, lon), .95, 2.95, .03, -.05, bois)
            s.baton(Q, 0, lon, .9, 1.0, .08, -.02, bois)
            s.baton(Q, 0, lon, 2.95, z1, .05, -.05, bois, bouts=True)
            o = P(a, z1 + .5, -.05)
            s.M.faces("voie_metal", np.array([Q(-.05, z1, .2), Q(lon + .05, z1, .2), o])[None], C["cuivre"])
            s.M.faces("voie_peinture", np.array([Q(-.05, z1, .2), P(a, z1, -.05), Q(lon + .05, z1, .2)])[None], C["ciel"])
            if nb == 3:
                s.ecrit(Q, "TELEGRAPH", lon / 2, 3.15, .056, .24, COUL["noir"], largeur=lon - .2)
        o = s.loc(P(a, 0, e / 2))
        s.col(o[0] - l + .2, o[0] + l - .2, o[1] - e / 2, o[1] + e / 2, 0, 3)

    def porte_bagages(s, P, q):
        a, l, z, zc = q["a"], q["l"], q["z"], q["zc"]
        n, vert = 9, np.asarray(C["volet"])
        for i in range(n):
            x0, x1 = a - l / 2 + i * l / n, a - l / 2 + (i + 1) * l / n
            s.pan(P, x0 + .006, x1 - .006, z, zc, -.12, s.ton(vert, .18) * 1.3)
        s.pan(P, a - l / 2, a + l / 2, z, zc, -.13, COUL["noir"])
        for zz in (.25, 1.35, 2.6):
            s.baton(P, a - l / 2, a + l / 2, zz, zz + .16, -.07, -.12, vert * .8)
        s.baton(P, a - l / 2 - .15, a + l / 2 + .15, zc, zc + .3, .04, 0, COUL["pierre_claire"], "voie_pierre", True)
        s.ecriteau(P, "BAGGAGE", a, zc + .56, 2.0, .38)

    def toits(s):
        # grand toit : quatre pans, égout à DC du mur
        h = math.hypot(1, PC)
        hy, hx, ze = (YB - YA) / 2 + DC, XC + DC, ZC
        T, yc, zr = hy * h, (YA + YB) / 2, ze + PC * hy
        bois = C["boiserie"]
        for sy in (-1, 1):
            s.versant((0, yc + sy * hy, ze), (1, 0, 0), np.array((0, -sy, PC)) / h, T, lambda t: -hx + t / h, lambda t: hx - t / h, dessous=0)
        for sx in (-1, 1):
            s.versant((sx * hx, yc, ze), (0, 1, 0), np.array((-sx, 0, PC)) / h, T, lambda t: -hy + t / h, lambda t: hy - t / h + 1e-3, dessous=0)
            for sy in (-1, 1):
                s.faitieres((sx * hx, yc + sy * hy, ze + .05), (sx * (hx - hy), yc, zr + .05))
        s.faitieres((-(hx - hy), yc, zr + .06), (hx - hy, yc, zr + .06), r=.16)
        # sous-face plate, planche de rive, gouttières
        for x0, x1, y0, y1 in ((-hx, hx, YA - DC, YA), (-hx, hx, YB, YB + DC), (-hx, -XC, YA, YB), (XC, hx, YA, YB)):
            s.b("voie_peinture", x0, x1, y0, y1, ze - .02, ze, C["ciel"], "z")
        for sy, y in ((-1, YA - DC), (1, YB + DC)):
            for g, d in ((-hx, -AVC - .02), (AVC + .02, hx)):
                s.b("voie_peinture", g, d, *sorted((y, y + sy * .04)), ze - .17, ze + .03, bois, "yYzxX")
                s.gouttiere((g, y + sy * .11, ze - .02), (d, y + sy * .11, ze - .02))
        for sx in (-1, 1):
            s.b("voie_peinture", *sorted((sx * hx, sx * (hx + .04))), YA - DC, YB + DC, ze - .17, ze + .03, bois, "xXzyY")
            s.gouttiere((sx * (hx + .11), YA - DC, ze - .02), (sx * (hx + .11), YB + DC, ze - .02))
            for y, sy in ((YA - .1, -1), (YB + .1, 1)):
                s.barre("voie_metal", (sx * (XC - .15), y + sy * (DC - .05), ze - .05), (sx * (XC - .15), y, ze - .75), .08, .08, C["cuivre"])
                s.descente(sx * (XC - .15), y, ze - .72, ZT + .2)
        s.lanterneau(yc, zr)
        for x, y in ((-6.2, 12.4), (6.2, 18.1)):
            s.cheminee(x, y, 9.4, 13.9)
            s.solin(x, y, .55, lambda a, b: ZC + PC * min(hy - abs(b - yc), hx - abs(a)))
        # ailes : pan voie, croupe au bout, pan ville brisé qui couvre l'arcade
        h, pl = math.hypot(1, PW), .24
        hl = math.hypot(1, pl)
        yr, zr, ze = (YWA + YWB) / 2, ZW + PW * (YWB - YWA) / 2, ZW - PW * DW
        prof = YL + .7 - YWB
        dy, xr = PW * DW / pl, XW - (YWB - YWA) / 2                           # retour de la croupe sur le coyau ; bout du faîte
        ye, zl = YWB + prof, ZW - pl * prof
        for sx in (-1, 1):
            u = (sx, 0, 0)
            s.versant((0, YWA - DW, ze), u, np.array((0, 1, PW)) / h, (yr - YWA + DW) * h, lambda t: XC, lambda t: XW + DW - t / h)
            s.versant((0, YWB, ZW), u, np.array((0, -1, PW)) / h, (YWB - yr) * h, lambda t: XC, lambda t: XW - t / h)
            s.versant((0, ye, zl), u, np.array((0, -1, pl)) / hl, prof * hl, lambda t: XC, lambda t: XW + min(DW, pl / PW * (prof - t / hl)), coupes=((prof - dy) * hl,))
            coude = DW * h
            s.versant((sx * (XW + DW), 0, ze), (0, 1, 0), np.array((-sx, 0, PW)) / h, (XW + DW - xr) * h, lambda t: YWA - DW + t / h,
                      lambda t: YWB + dy * (1 - t / coude) if t < coude else YWB - (t - coude) / h, coupes=(coude,))
            s.faitieres((sx * XC, yr, zr + .05), (sx * xr, yr, zr + .05))
            s.faitieres((sx * (XW + DW), YWA - DW, ze + .05), (sx * xr, yr, zr + .05))
            s.faitieres((sx * XW, YWB, ZW + .05), (sx * xr, yr, zr + .05))
            s.faitieres((sx * (XW + DW), YWB + dy, ze + .05), (sx * XW, YWB, ZW + .05))
            xa, xb = sorted((sx * XC, sx * (XW + DW)))
            s.b("voie_peinture", xa, xb, ye - .04, ye, zl - .16, zl + .02, bois, "yYzxX")
            s.gouttiere((xa, ye + .07, zl - .03), (xb, ye + .07, zl - .03))
            s.b("voie_peinture", *sorted((sx * (XW + DW), sx * (XW + DW - .04))), YWA - DW, YWB + dy, ze - .16, ze + .02, bois, "xXzyY")
            s.gouttiere((sx * (XW + DW + .07), YWA - DW, ze - .03), (sx * (XW + DW + .07), YWB + dy, ze - .03))
            s.barre("voie_peinture", (sx * (XW + DW - .02), YWB + dy, ze - .07), (sx * (XW + DW - .02), ye, zl - .07), .05, .18, bois)
            s.cheminee(sx * 18.9, 13.6, 5.0, 8.9, .42)
            s.solin(sx * 18.9, 13.6, .42, lambda a, b: ze + PW * min(yr - YWA + DW - abs(b - yr), XW + DW - abs(a)))
            x, pb = sx * (XC + .05), C["plomb"]                                 # plomb contre le corps central
            for p, q in (((YA, ze + PW * (YA - YWA + DW)), (yr, zr)), ((yr, zr), (YWB, ZW)), ((YWB, ZW), (YB, ZW - pl * (YB - YWB)))):
                s.barre("voie_peinture", (x, p[0], p[1] + .1), (x, q[0], q[1] + .1), .1, .26, s.ton(pb), "yYz")
            s.descente(sx * (XW + .08), YWA + .12, ze - .1)

    def lanterneau(s, y, z):
        """Lanternon de ventilation au faîte, toit de cuivre et girouette."""
        c, r = np.asarray(C["boiserie"]), .85
        s.b("voie_peinture", -r - .08, r + .08, y - r - .08, y + r + .08, z - .75, z + .15, c, "xXyY")
        s.b("voie_metal", -r - .14, r + .14, y - r - .14, y + r + .14, z + .15, z + .23, C["cuivre"])
        s.b("voie_peinture", -r + .12, r - .12, y - r + .12, y + r - .12, z + .23, z + 1.35, COUL["noir"], "xXyY")
        for f, m in (("av", 0), ("ar", 0), ("d", y), ("g", -y)):
            P = s.face(f, -r, r, y - r, y + r)
            for a in (-r + .08, 0, r - .08):
                s.baton(P, m + a - .08, m + a + .08, z + .23, z + 1.35, 0, -.12, c)
            for k in range(6):
                zz = z + .3 + k * .175
                s.M.faces("voie_peinture", P(np.array((m - r + .1, m + r - .1, m + r - .1, m - r + .1)), np.array((zz, zz, zz + .15, zz + .15)), np.array((-.02, -.02, -.11, -.11)))[None], c * .85)
        R = [(r + .3, z + 1.35), (r + .3, z + 1.45), (r * .72, z + 1.75), (r * .42, z + 2.2), (.1, z + 2.75)]
        F = []
        for (r0, z0), (r1, z1) in zip(R[:-1], R[1:]):
            for a, b in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
                F.append([(a[0] * r0, y + a[1] * r0, z0), (b[0] * r0, y + b[1] * r0, z0), (b[0] * r1, y + b[1] * r1, z1), (a[0] * r1, y + a[1] * r1, z1)])
        s.quads("voie_metal", F, np.array([s.ton(C["cuivre"], .1) for _ in F]))
        s.b("voie_peinture", -r - .3, r + .3, y - r - .3, y + r + .3, z + 1.33, z + 1.35, c, "z")
        s.cyl("voie_metal", (0, y, z + 2.7), (0, y, z + 4.0), .035, .02, 6, COUL["fer"])
        s.cyl("voie_metal", (0, y, z + 2.75), (0, y, z + 2.95), .13, .05, 8, C["laiton"], "a")
        for u in ((.45, 0), (0, .45)):
            s.barre("voie_metal", (-u[0], y - u[1], z + 3.2), (u[0], y + u[1], z + 3.2), .03, .03, COUL["fer"])
        g = np.array([(-.6, 0), (-.35, 0), (-.35, .1), (.15, .1), (.15, 0), (.55, 0), (.55, .26), (.42, .26), (.42, .42), (.3, .42), (.3, .26), (-.1, .26), (-.1, .45), (-.5, .45), (-.5, .16), (-.6, .16)])
        F = [(0, 1, 2, 15), (15, 2, 11, 14), (2, 3, 10, 11), (3, 4, 5, 6), (3, 6, 7, 10), (10, 7, 8, 9), (14, 11, 12, 13)]        # girouette : une petite machine
        s.deux_faces("voie_metal", [[(g[i, 0] * .95, y, z + 3.62 + g[i, 1] * .8) for i in f] for f in F], C["laiton"])

    def solin(s, x, y, d, fz):
        """Bavettes de plomb au pied d'une souche : fz(x, y) = dessus du toit."""
        l = d * 1.5 + .03
        d = d + .03
        q = [(x - l, y - d), (x + l, y - d), (x + l, y + d), (x - l, y + d)]
        for a, b in zip(q, q[1:] + q[:1]):
            s.barre("voie_peinture", (*a, fz(*a) + .1), (*b, fz(*b) + .1), .07, .3, s.ton(C["plomb"], .15))

    def cheminee(s, x, y, z0, z1, d=.55):
        l, br = d * 1.5, s.ton(C["brique"])
        s.massif(x - l, x + l, y - d, y + d, z0 - 1, z1, br * .85)
        for k, e in enumerate((.07, .14)):
            s.massif(x - l - e, x + l + e, y - d - e, y + d + e, z1 - .42 + k * .16, z1 - .26 + k * .16, br * .7)
        s.b("voie_pierre", x - l - .2, x + l + .2, y - d - .2, y + d + .2, z1 - .02, z1 + .1, COUL["pierre_claire"])
        for k in (-.5, .5):
            s.cyl("voie_pierre", (x + k * l, y, z1 + .1), (x + k * l, y, z1 + .65), .17, .13, 8, s.ton(C["tuile"]))
            s.cyl("voie_pierre", (x + k * l, y, z1 + .6), (x + k * l, y, z1 + .68), .18, .18, 8, C["tuile"], "b", COUL["suie"])

    # ------------------------------------------------ arcade, porche, terrasse
    def rang(s, P, a0, a1, z1, q, ep, imposte):
        """Mur d'arcade à deux faces : arcs, archivoltes, clefs, piles moulurées, collisions."""
        br, mo = C["brique"], C["moulure"]
        s.mur(P, a0, a1, -.05, z1, q, s.ton(br, .03), "brique", ep)
        s.mur(s.dos(P, ep), -a1, -a0, -.05, z1, [dict(k, a=-k["a"]) for k in q], np.asarray(br) * .95, tableaux=False)
        for k in q:
            s.anneau(P, k, .26, .07, 0, mo, 12, mode="crepi", chants="ie")
            s.clef(P, k, .12, .19, .42, .15)
        bords = [a0] + [v for k in sorted(q, key=lambda k: k["a"]) for v in (k["a"] - k["l"] / 2, k["a"] + k["l"] / 2)] + [a1]
        for g, d in zip(bords[::2], bords[1::2]):
            if d - g > .1:
                s.pile(P, g, d, ep, imposte)

    def pile(s, P, g, d, ep, imposte):
        """Socle et imposte d'une pile, et sa collision."""
        for z0, z1, e, c, mat in ((0, .5, .07, s.ton(COUL["pierre"]), "voie_pierre"), (imposte - .14, imposte, .07, C["moulure"], "voie_suie")):
            a, b, av, ar = g - e, d + e, e, -ep - e
            F = np.array([[(a, z0), (b, z0), (b, z1), (a, z1)], [(b, z0), (a, z0), (a, z1), (b, z1)], [(b, z0), (b, z0), (b, z1), (b, z1)], [(a, z0), (a, z0), (a, z1), (a, z1)],
                          [(a, z1), (b, z1), (b, z1), (a, z1)]])
            D = np.array([(av,) * 4, (ar,) * 4, (av, ar, ar, av), (ar, av, av, ar), (av, av, ar, ar)])
            s.M.faces(mat, P(F[..., 0], F[..., 1], D), c)
        p, q = s.loc(P(g, 0, 0)), s.loc(P(d, 0, -ep))
        s.col(*sorted((p[0], q[0])), *sorted((p[1], q[1])), -.1, 3.2)

    def arcade(s):
        mo, b, L = np.asarray(C["moulure"]), s.baie, s.L
        for sx in (-1, 1):                                                       # ailes
            x0, x1 = (XC, XW) if sx > 0 else (-XW, -XC)
            P = s.face("ar", x0, x1, 0, YL)
            s.rang(P, -x1, -x0, 4.42, [b(-sx * (XC + 1.625 + 3.25 * k), 2.3, -.05, 3.6, 1.15) for k in range(4)], .6, 2.4)
            s.bandeau(P, -x1, -x0, 3.94, 4.04, .07, mo, mode="crepi")
            for a in np.arange(-x1 + .45, -x0, 1.08):
                s.console(P, a, 4.2, .5, .22)
            P = s.face("d" if sx > 0 else "g", -XW, XW, 0, 0)
            a0, a1 = (YWB, YL - .6) if sx > 0 else (-YL + .6, -YWB)
            s.rang(P, a0, a1, 4.5, [b((a0 + a1) / 2, 1.9, -.05, 3.4, .95)], .5, 2.4)
            k = np.array((YL - .6, YL)) if sx > 0 else np.array((-YL, -YL + .6))
            s.mac(P, [(k[0], -.05), (k[1], -.05), (k[1], 4.42), (k[0], 4.42)], C["brique"])
            s.b("voie_peinture", x0, x1, YWB, YL - .6, 4.38, 4.4, C["ciel"], "z")
        P = s.face("ar", -XC, XC, 0, YP)
        s.rang(P, -XC, XC, ZT, [b(3.4 * k, 2.5, -.05, 3.95, 1.25) for k in (-2, -1, 0, 1, 2)], .7, 2.65)
        for f, sg in (("d", 1), ("g", -1)):
            P = s.face(f, -XC, XC, 0, 0)
            s.rang(P, *sorted((sg * YB, sg * (YP - .7))), ZT, [b(sg * 22.05, 1.8, -.05, 3.4, .9)], .5, 2.4)
            g, d = sorted((sg * YP, sg * (YP - .7)))
            s.mac(P, [(g, -.05), (d, -.05), (d, ZT), (g, ZT)], C["brique"])
        s.b("voie_peinture", -XC, XC, YB, YP - .7, ZT - .22, ZT - .2, C["ciel"], "z")
        for x in np.arange(-5.1, 6.8, 3.4):                                      # poutres du plafond
            s.b("voie_peinture", x - .1, x + .1, YB, YP - .7, ZT - .45, ZT - .2, np.asarray(C["boiserie"]) * .9, "xXz")
        # terrasse : corniche, dallage, balcon de fonte
        e, z = .28, ZT + .2
        s.b("voie_suie", -XC - e, XC + e, YB, YP + e, ZT + .02, z, mo, "xXYz")
        s.b("voie_suie", -XC - e / 2, XC + e / 2, YB, YP + e / 2, ZT - .14, ZT + .02, mo * .9, "xXYz")
        l = 2 * (XC + e) / 6
        s.quads(B, [[(x, YB, z), (x + l, YB, z), (x + l, YP + e, z), (x, YP + e, z)] for x in np.linspace(-XC - e, XC + e - l, 6)], np.asarray(C["pave"]) * .9, UP,
                np.array([[(.01, 21), (.01 + l, 21), (.01 + l, 25.3), (.01, 25.3)]] * 6))
        s.grille([(-XC - .1, YB + .05), (-XC - .1, YP + .1), (XC + .1, YP + .1), (XC + .1, YB + .05)], z, 1.0, 1.75)
        for x in (-5.1, -1.7, 1.7, 5.1):
            s.fougere(x, YP - .3, z + .36, .5, pot=True)
        for x, y, h, k in ((-3.4, 23.2, ZT - .2, 1.3), (0, 23.2, ZT - .2, 1.3), (3.4, 23.2, ZT - .2, 1.3), (-15, 21.7, 4.4, .95), (15, 21.7, 4.4, .95)):
            s.lanterne(x, y, h, k)
        # sol, soubassement
        F, U, K = [], [], []
        for x in np.arange(-XW, XW - .1, 2.15):
            y1 = YP + .3 if abs(x + 1.07) < XC + .3 else YL + .3
            F.append([(x, YWB, .002), (x + 2.15, YWB, .002), (x + 2.15, y1, .002), (x, y1, .002)])
            U.append([(.01, 0), (2.16, 0), (2.16, y1 - YWB), (.01, y1 - YWB)])
            K.append(s.ton(C["pave"], .08))
        s.quads(B, F, np.array(K), UP, np.array(U))
        s.zv = zv = max(L.sol(x, y) for x in np.linspace(-28, 25, 8) for y in np.linspace(24, 32, 5)) + .27            # trottoir : la chaussée reste au-dessus de l'herbe

        def nez(P, a0, a1):
            n = max(1, int(round((a1 - a0) / 1.6)))
            a = np.linspace(a0, a1, n + 1)
            for g, d in zip(a[:-1], a[1:]):
                s.baton(P, g + .006, d - .006, -.17, .004, .04, -.3, s.ton(C["dalle"]), "voie_pierre", True)
                s.pan(P, g + .004, d - .004, min(zv - .4, s.bas), -.17, 0, s.ton(COUL["pierre"], .15), "voie_pierre")
        for f, x, y, a0, a1 in (("ar", 0, YL + .3, -XW, -XC - .3), ("ar", 0, YL + .3, XC + .3, XW), ("ar", 0, YP + .3, -XC - .3, XC + .3), ("d", XC + .3, 0, YL + .3, YP + .3),
                                ("g", -XC - .3, 0, -YP - .3, -YL - .3), ("d", XW, 0, YWB, YL + .3), ("g", -XW, 0, -YL - .3, -YWB)):
            nez(s.face(f, x, x, y, y), a0, a1)
        # perron
        nm = max(2, int(math.ceil(-zv / .17)))
        hm = -zv / nm
        for k in range(1, nm):
            y = YP + .3 + .34 * (k - 1)
            for x0, x1 in ((-5.9, -2), (-2, 2), (2, 5.9)):
                s.b("voie_pierre", x0 + .004, x1 - .004, y, y + .38, -hm * k - .5, -hm * k, s.ton(C["dalle"], .1), "xXYZ")
            s.b("voie_pierre", XW + .34 * (k - 1), XW + .34 * k + .04, 20.8, 22.7, -hm * k - .5, -hm * k, s.ton(C["dalle"]), "XyYZ")
        yb = YP + .3 + .34 * (nm - 1)
        for x in (-6.35, 6.35):                                               # joues du perron, vasques
            s.b("voie_pierre", x - .42, x + .42, YP + .3, yb + .25, zv - .4, .12, s.ton(COUL["pierre"]), "xXY")
            s.b("voie_pierre", x - .48, x + .48, YP + .25, yb + .31, .12, .24, s.ton(C["dalle"]))
            s.vasque(x, (YP + yb) / 2 + .3, .24)
            s.col(x - .48, x + .48, YP + .3, yb + .3, -1.5, 1.4)
        s.col(-XW, XW, YWB, YL + .3, -1.5, 0)
        s.col(-XC - .3, XC + .3, YWB, YP + .3, -1.5, 0)
        s.col_pente([(-5.9, YP + .3, 0), (5.9, YP + .3, 0), (5.9, yb + .3, zv), (-5.9, yb + .3, zv)])
        s.col_pente([(XW, 20.7, 0), (XW + .34 * nm, 20.7, zv), (XW + .34 * nm, 22.8, zv), (XW, 22.8, 0)])
        # rampe au bout gauche de l'arcade
        xr = -XW - 6.2
        s.quads(B, [[(-XW, 20.7, 0), (xr, 20.7, zv), (xr, 22.7, zv), (-XW, 22.7, 0)]], C["pave"], UP, np.array([[(.01, 0), (6.21, 0), (6.21, 2), (.01, 2)]]))
        s.murets(-XW, xr, 0, zv, (20.7, 22.7), min(zv - .5, s.bas))
        for y in (20.7, 22.7):
            s.barre("voie_metal", (-XW, y, .98), (xr, y, zv + .98), .05, .05, C["fonte"])
            for f in np.linspace(.02, .98, 6):
                s.barre("voie_metal", (-XW - 6.2 * f, y, zv * f + .1), (-XW - 6.2 * f, y, zv * f + .98), .04, .04, C["fonte"])
        s.col_pente([(-XW, 20.7, 0), (xr - .1, 20.7, zv), (xr - .1, 22.7, zv), (-XW, 22.7, 0)])

    def grille(s, pts, z, h, pas):
        """Garde-corps ou clôture de fonte : poteaux, lisses, barreaux, losanges."""
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            L = math.hypot(x1 - x0, y1 - y0)
            u = np.array(((x1 - x0) / L, (y1 - y0) / L, 0))
            o = np.array((x0, y0, 0))
            q = lambda t, zz: o + u * t + UP * zz
            for zz, e in ((z + .1, .035), (z + h - .16, .03), (z + h, .055)):
                s.barre("voie_metal", q(0, zz), q(L, zz), e, e, C["fonte"])
            n = max(1, int(round(L / pas)))
            for t in np.linspace(0, L, n + 1):
                s.barre("voie_metal", q(t, z), q(t, z + h + .1), .06, .06, C["fonte"])
                s.cyl("voie_metal", q(t, z + h + .08), q(t, z + h + .2), .055, .01, 5, C["fonte"], "a")
            nb = int(L / .2)
            t = (np.arange(nb) + .5) * L / nb
            s.M.poutres("voie_metal", s.w([q(v, z + .1) for v in t]), s.w([q(v, z + h - .16) for v in t]), .018, .018, C["fonte"], "yYzZ")
            r = .066
            F = [[c - u * r, c - UP * r * 1.6, c + u * r, c + UP * r * 1.6] for c in (q(v + L / nb / 2, z + h * .45) for v in t[:-1:2])]
            s.deux_faces("voie_metal", F, C["fonte"], 1.0)

    # ------------------------------------------------ marquise
    @staticmethod
    def zm(y):
        return Z_M0 + (Z_M1 - Z_M0) * (y - Y_M0) / (Y_M1 - Y_M0)

    def marquise(s):
        zm, n = s.zm, 14
        pas = 2 * X_MARQ / n
        fo, cr, cu = np.asarray(C["fonte"]), np.asarray(C["boiserie"]), np.asarray(C["cuivre"]) * (.62, .55, .52)
        xs = [-X_MARQ + pas / 2 + pas * k for k in range(n)]
        # couverture de tôle à joints debout, sous-face de lattes
        for x in xs:
            a, b = x - pas / 2, x + pas / 2
            s.quads("voie_metal", [[(a, Y_M0, zm(Y_M0)), (b, Y_M0, zm(Y_M0)), (b, Y_M1, zm(Y_M1)), (a, Y_M1, zm(Y_M1))]], s.ton(cu, .12), UP)
            for k in range(5):
                xx = a + pas * (k + .5) / 5
                s.barre("voie_metal", (xx, Y_M0, zm(Y_M0) + .02), (xx, Y_M1, zm(Y_M1) + .02), .025, .05, cu * .8, "yYZ")
            yy = np.linspace(Y_M0 + .06, Y_M1, 19)
            F = [[(a, p + .006, zm(p) - .07), (b, p + .006, zm(p) - .07), (b, q - .006, zm(q) - .07), (a, q - .006, zm(q) - .07)] for p, q in zip(yy[:-1], yy[1:])]
            s.quads("voie_peinture", F, np.array([s.ton(C["latte"], .07) for _ in F]), (0, 0, -1))
        s.quads("voie_bois", [[(-X_MARQ, Y_M0, zm(Y_M0) - .06), (X_MARQ, Y_M0, zm(Y_M0) - .06), (X_MARQ, Y_M1, zm(Y_M1) - .06), (-X_MARQ, Y_M1, zm(Y_M1) - .06)]], COUL["noir"], (0, 0, -1))
        for x in np.arange(-X_MARQ + pas / 4, X_MARQ, pas / 2):                      # chevrons
            s.barre("voie_peinture", (x, Y_M0 + .05, zm(Y_M0) - .15), (x, Y_M1, zm(Y_M1) - .15), .09, .17, np.asarray(C["latte"]) * .82, "yYz")
        # colonnes et sablières
        for x in xs:
            s.colonne(x, Y_COL, zm(Y_COL) - .42)
            if abs(x) > XW + .5:                                                # aux bouts découverts, seconde file au fond du quai
                s.colonne(x, 9.75, zm(9.75) - .42, False)
        s.b("voie_metal", -X_MARQ, X_MARQ, Y_COL - .07, Y_COL + .07, zm(Y_COL) - .42, zm(Y_COL) - .22, fo, "xXyYz")
        s.b("voie_metal", -X_MARQ, X_MARQ, Y_COL - .1, Y_COL + .1, zm(Y_COL) - .24, zm(Y_COL) - .21, fo, "yYz")
        for sx in (-1, 1):
            s.b("voie_metal", *sorted((sx * XW, sx * X_MARQ)), 9.68, 9.82, zm(9.75) - .42, zm(9.75) - .22, fo, "xXyYz")
        # rives, chéneau, lambrequin découpé
        z0 = zm(Y_M0)
        s.b("voie_peinture", -X_MARQ, X_MARQ, Y_M0 - .04, Y_M0, z0 - .24, z0 + .04, C["volet"], "xXyYz")
        s.gouttiere((-X_MARQ - .05, Y_M0 - .11, z0), (X_MARQ + .05, Y_M0 - .11, z0))
        s.lambrequin((-X_MARQ, Y_M0 - .02, z0 - .2), (X_MARQ, Y_M0 - .02, z0 - .2))
        for sx in (-1, 1):
            x = sx * X_MARQ
            s.quads("voie_peinture", [[(x, Y_M0, z0 - .24), (x, Y_M1, zm(Y_M1) - .24), (x, Y_M1, zm(Y_M1) + .06), (x, Y_M0, z0 + .06)]], C["volet"], (sx, 0, 0))
            s.lambrequin((x + sx * .02, Y_M0, z0 - .2), (x + sx * .02, Y_M1, zm(Y_M1) - .2))
        # grande enseigne au milieu, au-dessus de la rive
        y, z = Y_M0 + .02, z0 + .12
        s.b("voie_peinture", -3.3, 3.3, y, y + .08, z, z + .82, C["volet"])
        for zz in (z - .04, z + .82):
            s.b("voie_peinture", -3.38, 3.38, y - .04, y + .12, zz, zz + .07, cr)
        for x in (-3.36, 3.3):
            s.b("voie_peinture", x, x + .07, y - .04, y + .12, z, z + .82, cr)
        for x in (-2.4, 0, 2.4):
            s.barre("voie_metal", (x, y + .08, z + .7), (x, y + 1.6, zm(y + 1.6)), .04, .04, COUL["fer"])
        s.M.texte("NEW ORLEANS", s.L(0, y - .004, z + .41), s.L.x, UP, .72, C["moulure"], largeur=6.0)
        # lampes, fougères, pendule double, écriteaux
        for k, x in enumerate(xs):
            s.suspension(x, 6.3, zm(6.3) - .24)
            if k % 2:
                s.fougere(x + pas / 2, 2.85, zm(2.85) - 1.0, .5, zm(2.85) - .24)
        s.pendule(-pas, 5.0, zm(5.0) - .24)
        for x, t in ((-pas * 3, "WAITING ROOM"), (pas * 4, "TO THE CITY")):
            z = zm(6.4) - .85
            s.b("voie_peinture", x - .03, x + .03, 5.35, 7.45, z - .2, z + .2, C["volet"])
            for y in (5.6, 7.2):
                s.barre("voie_metal", (x, y, z + .2), (x, y, zm(y) - .1), .02, .02, COUL["fer"])
            for sens in (-1, 1):
                s.lettres(t, s.L(x + sens * .034, 6.4, z), s.L.y * sens, UP, .23, C["moulure"], largeur=1.9)

    def colonne(s, x, y, h, riche=True):
        """Colonne de fonte cannelée, chapiteau à feuilles, consoles ajourées en arc. En peinture : le vert usé, sans plaques de rouille."""
        pe, c = "voie_peinture", np.asarray(C["colonne"]) * s.rng.uniform(.88, 1.12)
        pied = c * .7 + np.asarray(COUL["rouille"]) * .16                         # le bas s'écaille le premier
        s.b("voie_pierre", x - .24, x + .24, y - .24, y + .24, -.02, .12, s.ton(C["dalle"]), "xXyYZ")
        for z0, z1, r0, r1, k in ((.12, .24, .2, .19, pied), (.24, .36, .19, .125, pied * 1.1), (.36, .95, .125, .115, c * .92), (.95, 1.03, .15, .15, c * 1.15)):
            s.cyl(pe, (x, y, z0), (x, y, z1), r0, r1, 12, k, "b" if z0 in (.12, .95) else "")
        n, za, zb = 24, 1.03, h - .42                                            # fût à douze cannelures
        t = np.linspace(0, 2 * math.pi, n + 1)
        r = np.where(np.arange(n + 1) % 2, .083, .1)
        p = np.stack([r * np.cos(t), r * np.sin(t)], 1)
        q = lambda i, k, z: (x + p[i, 0] * k, y + p[i, 1] * k, z)
        for z0, z1, k0, k1, e in ((za, zb, 1, .86, 1.0),):
            s.quads(pe, [[q(i, k0, z0), q(i + 1, k0, z0), q(i + 1, k1, z1), q(i, k1, z1)] for i in range(n)], c * e)
        s.cyl(pe, (x, y, zb), (x, y, zb + .06), .13, .13, 12, c * 1.15, "a")
        s.cyl(pe, (x, y, zb + .06), (x, y, zb + .3), .085, .18, 12, c)
        F = []
        for v in np.arange(8) * math.pi / 4:                                     # feuilles du chapiteau
            u, w = np.array((math.cos(v), math.sin(v), 0)), np.array((-math.sin(v), math.cos(v), 0)) * .035
            o = np.array((x, y, zb + .06))
            F.append([o + u * .1 - w, o + u * .1 + w, o + u * .2 + w * .6 + UP * .2, o + u * .2 - w * .6 + UP * .2])
        s.deux_faces(pe, F, c * 1.3, .8)
        s.b(pe, x - .14, x + .14, y - .14, y + .14, zb + .3, h, c, "xXyYz")
        for ux, uy, R in ((1, 0, .95), (-1, 0, .95), (0, 1, .8), (0, -1, .8)) if riche else ((1, 0, .7), (-1, 0, .7)):       # arc et œil
            a = np.linspace(0, math.pi / 2, 7 if uy == 0 else 5)
            P = [(.1 + R * (1 - math.cos(v)), h - .02 - R * (1 - math.sin(v))) for v in a]
            for (d0, z0), (d1, z1) in zip(P[:-1], P[1:]):
                s.barre(pe, (x + ux * d0, y + uy * d0, z0), (x + ux * d1, y + uy * d1, z1), .045, .05, c, "yYz")
            if not riche:
                continue
            u, o, rr = np.array((ux, uy, 0.0)), np.array((x + ux * (.1 + R * .33), y + uy * (.1 + R * .33), h - .02 - R * .26)), R * .19
            d = [u * math.cos(v) + UP * math.sin(v) for v in np.linspace(0, 2 * math.pi, 9 if uy == 0 else 7)]
            s.deux_faces(pe, [[o + d[i] * rr, o + d[i + 1] * rr, o + d[i + 1] * (rr - .04), o + d[i] * (rr - .04)] for i in range(len(d) - 1)], c, 1.0)
        s.col(x - .16, x + .16, y - .16, y + .16, 0, 3.0)

    def lambrequin(s, p0, p1, pas=.2, h=.34):
        """Planchettes pointues, une longue une courte."""
        p0, d = np.asarray(p0, float), np.asarray(p1, float) - np.asarray(p0, float)
        n = int(round(np.hypot(*d[:2]) / pas))
        t = np.arange(n)[:, None] / n
        a, e = p0 + d * (t + .03 / n), p0 + d * (t + .97 / n)
        long = np.where(np.arange(n) % 2, h, h * .78)[:, None] * UP
        c = teinte(C["boiserie"], n, s.rng, .1)
        s.deux_faces("voie_peinture", np.stack([a - long * .72, (a + e) / 2 - long, e - long * .72, e], 1), c, .85)
        s.deux_faces("voie_peinture", np.stack([a - long * .72, e, a], 1), c, .85)

    def suspension(s, x, y, z):
        s.cyl("voie_metal", (x, y, z - .56), (x, y, z), .014, .014, 4, COUL["fer"])
        s.cyl("voie_metal", (x, y, z - .66), (x, y, z - .54), .07, .05, 6, C["volet"], "b")
        s.cyl("voie_metal", (x, y, z - .82), (x, y, z - .66), .27, .07, 10, C["volet"])
        F = [[(x + r * math.cos(t), y + r * math.sin(t), zz) for r, zz, t in ((.262, z - .82, t1), (.262, z - .82, t0), (.06, z - .68, t0), (.06, z - .68, t1))]
             for t0, t1 in ((k * math.pi / 5, (k + 1) * math.pi / 5) for k in range(10))]
        s.quads("voie_peinture", F, COUL["blanc"], (0, 0, -1))
        s.cyl("voie_glace", (x, y, z - .86), (x, y, z - .67), .07, .055, 8, C["globe"], "a")

    def lanterne(s, x, y, z, l):
        a = z - l
        s.cyl("voie_metal", (x, y, a + .5), (x, y, z), .014, .014, 4, COUL["fer"])
        s.cyl("voie_glace", (x, y, a), (x, y, a + .42), .11, .17, 6, C["globe"], "a")
        s.cyl("voie_metal", (x, y, a + .42), (x, y, a + .56), .22, .05, 6, C["fonte"], "a")
        s.cyl("voie_metal", (x, y, a - .06), (x, y, a), .05, .12, 6, C["fonte"], "a")
        for t in np.arange(6) * math.pi / 3:
            s.barre("voie_metal", (x + .115 * math.cos(t), y + .115 * math.sin(t), a), (x + .178 * math.cos(t), y + .178 * math.sin(t), a + .42), .018, .018, C["fonte"])

    def pendule(s, x, y, z):
        zc = z - .72
        s.cyl("voie_metal", (x, y, zc + .4), (x, y, z), .025, .025, 6, C["fonte"])
        s.cyl("voie_metal", (x - .1, y, zc), (x + .1, y, zc), .43, .43, 20, C["fonte"])
        for f in ("g", "d"):
            s.horloge(s.face(f, x - .08, x + .08, 0, 0), y if f == "d" else -y, zc, .36, .0)

    # ------------------------------------------------ plantes et petit mobilier
    def fougere(s, x, y, z, r, z_haut=None, pot=False, n=15):
        rng = s.rng
        if pot:
            s.cyl("voie_pierre", (x, y, z - .32), (x, y, z), .14, .2, 8, s.ton(C["tuile"]), "b", COUL["charbon"])
        else:
            s.cyl("voie_bois", (x, y, z - .16), (x, y, z), .09, .19, 7, COUL["ecorce"], "a")
            for t in (0, 2.1, 4.2):
                s.barre("voie_metal", (x + .17 * math.cos(t), y + .17 * math.sin(t), z), (x, y, z_haut), .01, .01, COUL["fer"], "yY")
        F = []
        for k in range(n):
            t = k * 2.4 + rng.uniform(-.2, .2)
            L, m = r * rng.uniform(.7, 1.1), rng.uniform(.1, .42)
            u, v, p = np.array((math.cos(t), math.sin(t), 0)), np.array((-math.sin(t), math.cos(t), 0)), np.array((x, y, z))
            a, b, c = p + u * .04, p + u * L * .5 + UP * m * .8, p + u * L + UP * (m * .8 - L * rng.uniform(.5, 1.0))
            F += [[a - v * .02, a + v * .02, b + v * .075, b - v * .075], [b - v * .075, b + v * .075, c + v * .006, c - v * .006]]
        s.deux_faces("voie_peinture", F, np.repeat(teinte(C["feuille"], n, rng, .4), 2, 0), .7)

    def palmier(s, x, y, z, r, n):
        """Palmier nain : palmes en éventail."""
        rng, F, c = s.rng, [], []
        for k in range(n):
            t, e = k * 2.4 + rng.uniform(-.2, .2), rng.uniform(.25, 1.25)
            u = np.array((math.cos(t) * math.cos(e), math.sin(t) * math.cos(e), math.sin(e)))
            v, p = np.array((-math.sin(t), math.cos(t), 0)), np.array((x, y, z))
            q = p + u * r * rng.uniform(.45, .7)
            F.append([p - v * .008, p + v * .008, q + v * .008, q - v * .008])
            k0 = s.ton(C["feuille"], .3)
            c.append(k0)
            for j in range(-2, 3):
                a = j * .5
                d = u * math.cos(a) + v * math.sin(a) - UP * .25 * abs(j) / 2
                m = (v * math.cos(a) - u * math.sin(a)) * (.085 if r < 1 else .045)
                if r < 1:
                    F.append([q - m * .5, q + m * .5, q + d * r * .5 - UP * r * .08])
                else:
                    F.append([q, q + d * r * .24 + m, q + d * r * .5 - UP * r * .08, q + d * r * .24 - m])
                c.append(k0 * rng.uniform(.85, 1.3))
        c = np.array(c)
        for k in (3, 4):                                                       # tiges et folioles larges ; folioles simples des petites plantes
            i = [j for j, f in enumerate(F) if len(f) == k]
            if i:
                s.deux_faces("voie_peinture", [F[j] for j in i], c[i])

    def plante(s, x, y, r=.85):
        s.cyl("voie_pierre", (x, y, 0), (x, y, .46), .19, .27, 10, s.ton(C["tuile"]), "b", COUL["charbon"])
        s.cyl("voie_pierre", (x, y, .4), (x, y, .47), .29, .29, 10, s.ton(C["tuile"]))
        s.palmier(x, y, .42, r, 8)

    def vasque(s, x, y, z):
        c = s.ton(C["moulure"])
        for z0, z1, r0, r1 in ((0, .1, .24, .22), (.1, .3, .1, .1), (.3, .62, .13, .42), (.62, .7, .46, .46)):
            s.cyl("voie_suie", (x, y, z + z0), (x, y, z + z1), r0, r1, 12, c, "b" if z1 != .62 else "", COUL["charbon"] if z1 == .7 else None)
        s.palmier(x, y, z + .68, .95, 10)

    def malle(s, x, y, z, l, p, h, col, t=0.0):
        """Malle bombée cerclée."""
        ct, st = math.cos(t), math.sin(t)
        q = lambda a, b, c: (x + a * ct - b * st, y + a * st + b * ct, z + c)
        pr = [(-p / 2, 0), (-p / 2, h * .72), (-p * .34, h * .92), (0, h), (p * .34, h * .92), (p / 2, h * .72), (p / 2, 0)]
        F = [[q(-l / 2, *u), q(l / 2, *u), q(l / 2, *v), q(-l / 2, *v)] for u, v in zip(pr[:-1], pr[1:])]
        s.quads("voie_peinture", F, col)
        for sx in (-1, 1):
            c = q(sx * l / 2, 0, h * .5)
            s.quads("voie_peinture", [[c, q(sx * l / 2, *u), q(sx * l / 2, *v)] for u, v in zip(pr[:-1], pr[1:])], np.asarray(col) * .85, (sx * ct, sx * st, 0))
        for a in (-l * .32, l * .32, -l * .47, l * .47):
            e = lambda u: (u[0] * 1.04, u[1] + .012)
            s.quads("voie_bois", [[q(a - .025, *e(u)), q(a + .025, *e(u)), q(a + .025, *e(v)), q(a - .025, *e(v))] for u, v in zip(pr[:-1], pr[1:])], COUL["planche"])
        s.quads("voie_metal", [[q(-.06, -p / 2 - .02, h * .5), q(.06, -p / 2 - .02, h * .5), q(.06, -p / 2 - .02, h * .74), q(-.06, -p / 2 - .02, h * .74)]], C["laiton"], (st, -ct, 0))

    def valise(s, x, y, l, p, h, col, t=0.0, z=0.0):
        L = s.L
        c, d = L.x * math.cos(t) + L.y * math.sin(t), -L.x * math.sin(t) + L.y * math.cos(t)
        o = L(x, y, z + h / 2)
        s.M.boites("voie_peinture", o, c * l / 2, d * p / 2, UP * h / 2, col, "xXyYZ")
        for k in (-1, 1):
            s.M.boites("voie_peinture", o + c * k * l * .33, c * .02, d * (p / 2 + .008), UP * (h / 2 + .008), np.asarray(col) * .5, "yYZxX")
        s.M.boites("voie_metal", o + UP * (h / 2 + .03), c * .09, d * .015, UP * .015, COUL["noir"], "xXyYZ")

    def seaux(s, P, a, z):
        """Râtelier de seaux d'incendie."""
        s.baton(P, a - .75, a + .75, z + .42, z + .5, .05, 0, C["boiserie"], bouts=True)
        s.pan(P, a - .7, a + .7, z + .52, z + .74, .02, C["rouge"])
        s.ecrit(P, "FIRE", a, z + .63, .026, .16, C["moulure"])
        for k in range(4):
            c = a - .54 + k * .36
            s.M.cylindre("voie_peinture", P(c, z, .16), P(c, z + .27, .16), .085, .125, 8, C["rouge"], "a")
            s.M.cylindre("voie_peinture", P(c, z + .23, .16), P(c, z + .24, .16), .118, .118, 8, COUL["sciure"], "b")
            for e in (-.12, .12):
                s.M.poutre("voie_metal", P(c + e, z + .27, .16), P(c, z + .46, .06), .012, .012, COUL["fer"], "yYzZ")

    def tableau(s, P, a, z):
        """Tableau des départs : les arrêts de la ligne, dans l'ordre."""
        arrets = [n for n in s.g.get("arrets", []) if n != s.g["nom"]]
        l, h = 2.7, .82 + .2 * max(len(arrets), 1)
        g, d = a - l / 2, a + l / 2
        s.baton(P, g - .1, d + .1, z - .1, z + h + .1, .06, 0, s.ton(COUL["planche"]) * .8, "voie_bois", True)
        s.pan(P, g, d, z, z + h, .066, (.013, .018, .016))
        s.ecrit(P, "LANTERN PEAK RAILWAY", a, z + h - .17, .072, .16, C["laiton"], gras=.2, largeur=l - .3)
        s.pan(P, g + .08, d - .08, z + h - .32, z + h - .305, .07, C["papier"])
        s.ecrit(P, "DEPARTURES", g + .1, z + h - .43, .072, .1, C["papier"], cale="g")
        s.ecrit(P, "TIME", d - .32, z + h - .43, .072, .1, C["papier"])
        for i, nom in enumerate(arrets):
            zz, m = z + h - .64 - i * .2, 520 + 60 + i * 47 + (i * i) % 7 * 3
            s.ecrit(P, nom.upper(), g + .1, zz, .072, .115, COUL["blanc"], cale="g", gras=.14, largeur=l - .85)
            s.ecrit(P, "%d:%02d" % ((m // 60 - 1) % 12 + 1, m % 60), d - .32, zz, .072, .115, COUL["blanc"], gras=.14)
            s.pan(P, g + .08, d - .08, zz - .1, zz - .096, .069, (.08, .09, .08))

    def affiche(s, P, a, z, genre, l=.8, h=1.15):
        """Affiches inventées : fond, image en aplats, titre."""
        passe = s.rng.uniform(.24, .42)

        def q(pts, c, e):
            c = np.asarray(c, float) * (1 - passe) + np.array((.50, .45, .34)) * passe       # couleurs mangées par le soleil
            s.M.faces("voie_peinture", P(np.array([a + (p[0] - .5) * l for p in pts]), np.array([z + p[1] * h for p in pts]), .032 + e * .002)[None], c)
        s.baton(P, a - l / 2 - .05, a + l / 2 + .05, z - .05, z + h + .05, .03, 0, s.ton(COUL["planche"]) * .6, "voie_bois", True)
        q([(0, 0), (1, 0), (1, 1), (0, 1)], s.ton(C["papier"], .1), 0)
        ciel = lambda c: q([(.06, .24), (.94, .24), (.94, .96), (.06, .96)], c, 1)
        if genre == "pic":
            ciel((.30, .42, .42))
            q([(.06, .5), (.94, .5), (.94, .62), (.06, .62)], (.50, .30, .14), 2)
            q([(.12, .36), (.88, .36), (.6, .78), (.44, .84)], (.10, .13, .20), 3)
            q([(.36, .7), (.56, .66), (.6, .78), (.44, .84)], (.65, .66, .62), 4)
            q([(.06, .24), (.94, .24), (.94, .42), (.06, .36)], (.04, .09, .05), 5)
            q([(.2, .29), (.62, .31), (.62, .37), (.2, .35)], (.35, .04, .02), 6)
            t = ("LANTERN PEAK", "BY RAIL")
        elif genre == "arche":
            ciel((.62, .36, .14))
            q([(.06, .24), (.94, .24), (.94, .4), (.06, .36)], (.22, .06, .03), 2)
            v = np.linspace(0, math.pi, 9)
            e, i = (np.stack([.5 - kx * np.cos(v), .36 + kz * np.sin(v)], 1) for kx, kz in ((.36, .44), (.22, .30)))
            for j in range(8):
                q([i[j], i[j + 1], e[j + 1], e[j]][::-1], np.array((.34, .10, .04)) * (.8 + .05 * j), 3)
            t = ("THE GREAT ARCH", "RED LANDS TOUR")
        elif genre == "vapeur":
            ciel((.16, .28, .36))
            q([(.06, .24), (.94, .24), (.94, .4), (.06, .4)], (.05, .10, .12), 2)
            q([(.16, .36), (.84, .36), (.88, .44), (.14, .44)], (.6, .56, .44), 3)
            q([(.24, .44), (.76, .44), (.74, .54), (.26, .54)], (.55, .5, .38), 3)
            for x in (.34, .42):
                q([(x, .54), (x + .04, .54), (x + .04, .76), (x, .76)], (.02, .02, .02), 3)
            q([(.36, .76), (.5, .76), (.86, .92), (.5, .9)], (.35, .33, .3), 3)
            t = ("BAYOU STEAMERS", "DAILY AT NOON")
        elif genre == "glace":
            ciel((.60, .60, .52))
            q([(.24, .34), (.56, .3), (.56, .66), (.24, .7)], (.28, .46, .56), 2)
            q([(.56, .3), (.78, .38), (.78, .72), (.56, .66)], (.16, .32, .42), 2)
            q([(.24, .7), (.56, .66), (.78, .72), (.46, .78)], (.62, .74, .78), 2)
            t = ("FROZEN LAKE ICE", "PURE & CLEAR")
        else:
            ciel((.36, .05, .03))
            q([(.5, .3), (.86, .6), (.5, .9), (.14, .6)], (.62, .44, .1), 2)
            q([(.5, .42), (.7, .6), (.5, .78), (.3, .6)], (.05, .03, .06), 3)
            t = ("JAZZ BALL", "SATURDAY NIGHT")
        s.ecrit(P, t[0], a, z + .165 * h, .037, .085, COUL["noir"], largeur=l * .86)
        s.ecrit(P, t[1], a, z + .075 * h, .037, .06, C["rouge"], largeur=l * .8)

    def banc(s, x, y, sens=1, l=.95):
        """Banc de gare : lames, pieds de fonte à accoudoirs. sens = 1 : tourné vers la voie."""
        c, f = s.ton(COUL["planche"], .15) * .95, C["fonte"]
        yy = lambda a, b: sorted((y + sens * a, y + sens * b))
        for k in range(4):
            s.b("voie_bois", x - l, x + l, *yy(-.28 + k * .125, -.17 + k * .125), .43, .46, c, "xXyYzZ" if k in (0, 3) else "zZ")
            s.b("voie_bois", x - l, x + l, *yy(.235 + k * .025, .265 + k * .025), .53 + k * .12, .63 + k * .12, c * (.92 + .05 * k), "yYZ")
        for a in (.1 - l, l - .1):
            p = [(-.3, .0), (-.25, .42), (.22, .42), (.33, .97)]
            for (y0, z0), (y1, z1) in zip(p[:-1], p[1:]):
                s.barre("voie_metal", (x + a, y + sens * y0, z0), (x + a, y + sens * y1, z1), .05, .035, f)
            s.barre("voie_metal", (x + a, y + sens * .1, .42), (x + a, y + sens * .3, 0), .05, .035, f)
            s.barre("voie_metal", (x + a, y - sens * .25, .42), (x + a, y - sens * .25, .66), .04, .03, f)
            s.barre("voie_metal", (x + a, y - sens * .29, .66), (x + a, y + sens * .28, .68), .06, .03, f)
        s.col(x - l, x + l, y - .33, y + .33, 0, .46)

    def sac(s, x, y, z):
        """Sac de toile debout, un peu affaissé, col noué."""
        rng, n = s.rng, 9
        t, u = np.arange(n) * 2 * math.pi / n, rng.uniform(-.07, .07, 2)
        c, k = np.asarray(COUL["toile"]) * rng.uniform(.7, 1.0), rng.uniform(.9, 1.1)
        A = []
        for h, r in ((0, .19), (.10, .25), (.30, .235), (.45, .15), (.52, .05), (.60, .085)):
            e = rng.uniform(.9, 1.1, n)
            A.append(np.stack([x + u[0] * h * 2 + np.cos(t) * r * e * k, y + u[1] * h * 2 + np.sin(t) * r * e * .85 * k, np.full(n, z + h * k)], 1))
        F = [[A[i][j], A[i][(j + 1) % n], A[i + 1][(j + 1) % n], A[i + 1][j]] for i in range(len(A) - 1) for j in range(n)]
        s.quads("voie_peinture", F, c * np.repeat((.75, 1.0, 1.0, .85, .7), n)[:, None])
        s.quads("voie_peinture", [[A[-1].mean(0) - UP * .04, A[-1][j], A[-1][(j + 1) % n]] for j in range(n)], c * .5)

    def diable(s, x, y):
        for k in (-.18, .18):
            s.barre("voie_bois", (x + k, y - .1, .06), (x + k, y + .42, 1.35), .05, .05, COUL["charpente"])
            s.cyl("voie_metal", (x + k * 1.35 - .025, y + .1, .14), (x + k * 1.35 + .025, y + .1, .14), .14, .14, 10, COUL["fer"], "ab")
        for f in (.2, .5, .8):
            s.barre("voie_metal", (x - .2, y - .1 + .52 * f, .06 + 1.29 * f), (x + .2, y - .1 + .52 * f, .06 + 1.29 * f), .04, .02, COUL["fer"])
        s.b("voie_metal", x - .2, x + .2, y - .35, y - .08, .03, .05, COUL["fer"])

    def bascule(s, x, y):
        """Balance à bagages à cadran."""
        s.b("voie_metal", x - .42, x + .42, y - .75, y - .05, .02, .14, C["fonte"])
        s.b("voie_bois", x - .38, x + .38, y - .7, y - .1, .14, .17, COUL["planche"], "xXyYZ")
        s.b("voie_metal", x - .1, x + .1, y, y + .16, 0, 1.3, C["fonte"])
        s.cyl("voie_metal", (x, y - .02, 1.55), (x, y + .16, 1.55), .25, .25, 16, C["laiton"], "b")
        s.horloge(s.face("av", 0, 0, y - .02, 0), x, 1.55, .22, .0)
        s.col(x - .42, x + .42, y - .75, y + .2, 0, 1.2)

    def corbeille(s, x, y, z=0.0):
        s.cyl("voie_metal", (x, y, z + .05), (x, y, z + .8), .2, .25, 10, C["fonte"], "b", COUL["noir"])
        for k in (.1, .72):
            s.cyl("voie_metal", (x, y, z + k), (x, y, z + k + .06), .235, .265, 10, np.asarray(C["fonte"]) * 1.6)

    def balles(s, x, y, n, rng):
        """Balles de coton cerclées."""
        for i in range(n):
            a, b, z = x + (i % 3) * .95 + (i // 6) * .4, y + (i // 3 % 2) * .75, 0 if i < 6 else .62
            s.b("voie_peinture", a - .43, a + .43, b - .33, b + .33, z, z + .6, s.ton((.52, .46, .34), .1), "xXyYZ")
            for k in (-.22, .22):
                s.b("voie_metal", a + k - .015, a + k + .015, b - .336, b + .336, z, z + .606, COUL["fer"], "xXyYZ")

    def vie_du_quai(s):
        rng, L = s.rng, s.L
        for x, y in ((-19.2, 9.75), (-8.0, 4.9), (-1.7, 8.95), (1.7, 8.95), (12.0, 9.75), (24.0, 6.8), (-27.0, 9.2)):
            s.banc(x, y, l=.68 if abs(x) < 2 else .95)
        P, Pw = s.face("av", 0, 0, YA, 0), s.face("av", 0, 0, YWA, 0)
        s.tableau(P, 6.55, 1.0)
        s.affiche(P, -1.7, 1.2, "pic")
        s.affiche(P, 1.7, 1.2, "arche")
        for a, g in ((-15.0, "jazz"), (-18.25, "vapeur"), (11.75, "glace")):
            s.affiche(Pw, a, 1.2, g)
        s.seaux(Pw, 14.6, 1.0)
        vg.chariot(SansTas(s.M), s.ici(-3.9, 5.7), rng)
        for a, b in ((.15, -.1), (.42, .2)):
            s.sac(-3.9 + a * s.r.cote, 5.7 + b, .645)
        s.col(-5.0, -2.8, 5.2, 6.2, 0, .95)
        for x, y, z, l, p, h, c, t in ((10.6, 6.4, 0, 1.0, .58, .62, (.05, .075, .06), .1), (11.75, 6.55, 0, .85, .5, .52, (.16, .06, .03), -.12), (10.65, 6.42, .63, .8, .48, .42, (.12, .085, .04), .3)):
            s.malle(x, y, z, l, p, h, c, t)
        s.col(10.0, 12.3, 6.0, 6.9, 0, .9)
        for x, y, l, h, c, t in ((-6.7, 5.35, .62, .42, C["cuir"], .15), (-6.1, 5.45, .5, .36, (.07, .03, .02), -.3), (9.6, 8.9, .58, .4, (.18, .10, .045), .05), (10.2, 9.0, .45, .32, C["cuir"], .4),
                                 (25.3, 6.5, .6, .4, (.05, .045, .04), .2)):
            s.valise(x, y, l, .2, h, c, t)
        for i in range(7):                                                       # sacs de courrier devant la porte des bagages
            x, y, z = 15.6 + rng.uniform(-.7, .7), 9.3 + rng.uniform(-.35, .35), 0 if i < 5 else .3
            s.sac(x, y, z)
        s.diable(18.3, 9.5)
        for k, (x, y, z) in enumerate(((21.9, 4.6, 0), (22.75, 4.7, 0), (22.3, 4.65, .6), (23.6, 4.55, 0))):       # caisses de glace et sciure
            c = s.ton(COUL["planche"], .2)
            s.b("voie_bois", x - .38, x + .38, y - .28, y + .28, z, z + .58, c, "xXyYZ")
            for zz in (.04, .48):
                s.b("voie_bois", x - .4, x + .4, y - .3, y + .3, z + zz, z + zz + .08, c * .7, "xXyYZ")
            s.ecrit(s.face("av", 0, 0, y - .28, 0), "ICE", x, z + .3, .004, .2, (.05, .10, .16))
        s.b("voie_glace", 23.25, 23.95, 4.3, 4.8, .58, .98, COUL["glace"], "xXyYZ")
        s.M.tas("voie_roche", L(23.9, 4.2, -.02), .5, .35, .12, COUL["sciure"], rng, 9, 3, .3)
        s.col(21.5, 24.0, 4.2, 5.0, 0, 1.0)
        for x, y in ((28.3, 8.9), (29.0, 9.1), (28.6, 8.25), (-24.4, 9.3)):
            vg.tonneau(s.M, L(x, y, 0), rng)
        s.col(27.9, 29.4, 7.9, 9.5, 0, .9)
        s.corbeille(5.0, 9.0)
        s.corbeille(-16.6, 9.7)
        s.bascule(20.95, 10.0)
        for x, y in ((-5.35, 9.05), (8.2, 9.1), (-8.9, 9.7), (-21.0, 9.8)):
            s.plante(x, y)
        s.taches()

    def taches(s):
        """Usure du quai : taches d'huile et de suie ; herbe au pied des murs."""
        rng, L = s.rng, s.L
        for i in range(24):
            x, y = rng.uniform(-34, 34), rng.uniform(2.3, 8.8) if i > 9 else rng.uniform(2.3, 3.0)
            if x < -29 and y > 5.2:
                continue
            r, n, z = rng.uniform(.12, .5), 13, .002 + i * .0001
            t = np.arange(n) * 2 * math.pi / n
            q = np.stack([x + np.cos(t) * r * rng.uniform(.75, 1.15, n) * 1.5, y + np.sin(t) * r * rng.uniform(.75, 1.15, n) * .8, np.full(n, z)], 1)
            T = np.array([[(x, y, z), q[j], q[(j + 1) % n]] for j in range(n)])
            s.quads(B, T, np.asarray(C["pave"]) * rng.uniform(.6, .85), UP, T[..., :2] + (X_QUAI + 1, 0))
        pieds = [(x + rng.uniform(-.2, .2), Y_NEZ - .12) for x in np.arange(-41, 42, .9)]
        for x0, x1, y in ((-35.8, -30, s.y_bout + .15), (-30, -21.9, Y_QUAI + .15), (22, 25.4, 20.2), (25.8, 35.8, 20.9), (-28.4, -22, 23.0), (25.6, 25.9, 24)):
            pieds += [(x, y + rng.uniform(0, .12)) for x in np.arange(x0, x1, .5) if rng.uniform() < .7]
        vg.touffes(s.M, [L(x, y, L.sol(x, y)) for x, y in pieds], rng, 5)
        vg.touffes(s.M, [L(x, YL + .33, s.zv) for x in np.arange(-21, 21, .8) if abs(x) > 9.2 and rng.uniform() < .6], rng, 4)

    # ------------------------------------------------ salle des pas perdus
    def salle(s):
        """Ce que l'on devine par les portes : carrelage, boiseries, bancs dos à dos, guichets, lampes ; tout est sombre."""
        x1, y0, y1, h = 7.9, YA + .33, YB - .33, 4.6
        n, m = 9, 6
        dx, dy = 2 * x1 / n, (y1 - y0) / m
        F, K = [], []
        for i in range(n):
            for j in range(m):
                a, b = -x1 + dx * i, y0 + dy * j
                F.append([(a, b, .003), (a + dx, b, .003), (a + dx, b + dy, .003), (a, b + dy, .003)])
                K.append((.16, .14, .11) if (i + j) % 2 else (.05, .035, .028))
        s.quads("voie_suie", F, np.array(K), UP)
        s.b("voie_peinture", -x1, x1, y0, y1, h, h + .02, (.16, .13, .085), "z")
        for f in ("av", "ar"):                                                    # façades vues de dedans
            s.mur(s.dos(s.face(f, -XC, XC, YA, YB), .33), -x1, x1, 0, h, s.portes, (.15, .11, .06), "crepi", tableaux=False)
        for q, a0, a1 in ((s.face("d", 0, -x1, 0, 0), y0, y1), (s.face("g", x1, 0, 0, 0), -y1, -y0)):
            s.pan(q, a0, a1, 0, 1.5, 0, (.05, .028, .014), "voie_bois")
            s.pan(q, a0, a1, 1.5, h, 0, (.16, .115, .06))
        # cloison de boiserie en travers : on ne voit jamais le jour d'une façade à l'autre ; guichet, pendule et bancs sur ses deux faces
        ym, bois = 15.25, np.asarray(COUL["charpente"])
        for f, sy in (("av", -1), ("ar", 1)):
            P = s.face(f, -x1, x1, ym - .08, ym + .08)
            s.pan(P, -x1, x1, 0, 1.45, 0, (.17, .085, .040), "voie_bois")
            s.pan(P, -x1, x1, 1.45, h, 0, (.42, .330, .180))
            for z, e in ((1.45, .07), (3.55, .05), (.12, .04)):
                s.baton(P, -x1, x1, z, z + .1, e, 0, bois * .8, "voie_bois")
            for a in np.arange(-7.2, 7.3, 1.2):                                  # panneaux et montants
                s.baton(P, a - .05, a + .05, .22, 3.55, .03, 0, bois * .7, "voie_bois")
            s.pan(P, -1.05, 1.05, 1.1, 2.55, .035, (.72, .48, .17))             # guichet : lueur chaude, employé absent
            for k in range(6):
                s.pan(P, -.95 + k * .32, -.7 + k * .32, 1.75, 2.35, .038, s.ton(C["papier"], .3) * .8)
            for a in np.linspace(-1.0, 1.0, 11):
                s.baton(P, a - .013, a + .013, 1.12, 2.55, .08, .065, C["laiton"], "voie_metal")
            for a in (-1.12, 1.12):
                s.baton(P, a - .07, a + .07, 1.0, 2.62, .1, 0, bois, "voie_bois")
            s.baton(P, -1.3, 1.3, 1.0, 1.1, .34, 0, COUL["planche"], "voie_bois", True)
            s.baton(P, -1.25, 1.25, 2.6, 2.95, .11, 0, C["volet"], bouts=True)
            s.ecrit(P, "TICKETS", 0, 2.775, .115, .24, C["moulure"])
            s.horloge(P, 0, 3.32 + .38, .3, .06)
            for a, t in ((-3.4, "LADIES"), (3.4, "SMOKING")):                   # bancs au dossier de lattes, dans l'axe des portes latérales
                for z0, z1, p0, p1 in ((.4, .46, .12, .62), (.46, 1.2, .1, .15)):
                    s.baton(P, a - 1.25, a + 1.25, z0, z1, p1, p0, bois * 1.5, "voie_bois", True)
                for k in (-1.25, 1.25):
                    s.baton(P, a + k - .05, a + k + .05, 0, .74, .62, .1, bois, "voie_bois", True)
                s.baton(P, a - .75, a + .75, 2.5, 2.8, .07, 0, C["volet"], bouts=True)
                s.ecrit(P, t, a, 2.65, .075, .18, C["moulure"], largeur=1.3)
            for a in (-5.9, 5.9):                                              # portes closes
                s.pan(P, a - .5, a + .5, .05, 2.2, .04, (.035, .055, .042))
        for x, y in ((-3.4, 12.4), (3.4, 12.4), (0, 18.1)):
            s.lanterne(x, y, h, 1.3)

    # ------------------------------------------------ côté ville
    def parvis(s):
        rng, L, zv = s.rng, s.L, s.zv
        y0, y1, x0, x1 = YL + .3, 29.2, -28.5, 25.4
        F, U, K = [], [], []
        for x in np.arange(x0, x1 - .1, 1.925):                                    # trottoir de brique, bordure de granit
            for a, b in ((y0, 26.5), (26.5, y1 - .3)):
                F.append([(x, a, zv), (x + 1.925, a, zv), (x + 1.925, b, zv), (x, b, zv)])
                U.append([(a - 20, .01), (a - 20, 1.93), (b - 20, 1.93), (b - 20, .01)])
                K.append(s.ton(C["pave"], .12) * (1.0, .95, .92))
            s.b("voie_pierre", x + .005, x + 1.92, y1 - .3, y1, zv - .6, zv + .005, s.ton(C["dalle"], .12), "YZ")
        s.quads(B, F, np.array(K), UP, np.array(U))
        for x, f, a, b in ((x0, "g", -y1, -y0), (x1, "d", y0, y1)):
            P = s.face(f, x, x, 0, 0)
            s.mac(P, [(a, zv - .7), (b, zv - .7), (b, zv - .12), (a, zv - .12)], np.asarray(C["pave"]) * .8)
            for k in np.linspace(a, b, 4)[:-1]:
                s.baton(P, k + .005, k + (b - a) / 3 - .005, zv - .14, zv + .006, .04, -.2, s.ton(C["dalle"], .12), "voie_pierre", True)
        zr, ny = zv - .16, 6                                                         # pavés de la chaussée
        yy = np.linspace(y1, 31.7, ny + 1)
        F, K = [], []
        for x in np.arange(x0, x1 - .1, .77):
            for j in range(ny):
                d, z = .18 * (j % 2), zr + rng.uniform(-.008, .008) - .08 * (j / ny) ** 2
                F.append([(x + d + .008, yy[j] + .007, z), (x + d + .762, yy[j] + .007, z), (x + d + .762, yy[j + 1] - .007, z), (x + d + .008, yy[j + 1] - .007, z)])
                K.append(s.ton(C["dalle"], .2) * .44 * (1.04, .98, .9))
        s.quads("voie_pierre", F, np.array(K), UP)
        s.b("voie_pierre", x0, x1 + .2, y1, 31.72, zr - .5, zr - .1, (.085, .075, .06), "xXYZ")
        for x in (-22.5, -8.3, 8.3, 20.5):
            s.reverbere(x, 28.55, zv)
        s.boite_lettres(-10.6, 28.3, zv)
        s.corbeille(10.6, 28.3, zv)
        for x in (-13.6, 13.6):
            s.banc_ville(x, 27.6, zv)
        x = 16.4                                                                     # arrêt de tramway
        s.cyl("voie_metal", (x, 28.7, zv), (x, 28.7, zv + 2.7), .05, .04, 8, C["fonte"], "b")
        for f, a in (("av", x), ("ar", -x)):
            P = s.face(f, 0, 0, 28.65, 28.75)
            s.pan(P, a - .3, a + .3, zv + 2.05, zv + 2.6, .0, C["rouge"])
            s.ecrit(P, "CAR", a, zv + 2.45, .006, .17, COUL["blanc"])
            s.ecrit(P, "STOP", a, zv + 2.2, .006, .17, COUL["blanc"])
        for x in (-5.6, -3.4, 3.4, 5.6):                                             # bornes d'attache des fiacres
            s.cyl("voie_metal", (x, 28.8, zv), (x, 28.8, zv + .95), .07, .05, 8, C["fonte"])
            s.cyl("voie_metal", (x, 28.8, zv + .95), (x, 28.8, zv + 1.1), .085, .05, 8, C["fonte"], "ab")
        s.abreuvoir(-17.6, 28.4, zv)
        for x in (-20.3, -12.1, 11.9, 18.6):
            s.palmier_bac(x, 27.7, zv)
        s.allee(x1, y1)
        s.col(x0, x1, y0, y1, zv - 1, zv)
        s.col(x0, x1, y1, 31.7, zv - 1, zr - .02)
        # sous l'arcade
        P = s.face("ar", 0, 0, 0, YB)
        for a, g, l in ((-1.7, "vapeur", .8), (1.7, "pic", .8), (5.2, "arche", .7), (-5.2, "jazz", .7)):
            s.affiche(P, a, 1.2, g, l, l * 1.44)
        for x in (-11.75, 11.75, 18.2):
            s.banc(x, YWB + .5, -1)
        for x in (-20.8, 20.8):
            s.plante(x, YWB + .45, .8)

    def palmier_bac(s, x, y, z):
        """Palmier en bac de bois cerclé : stipe à écailles, palmes en éventail, palmes sèches rabattues."""
        rng, d = s.rng, .42
        s.b("voie_bois", x - d, x + d, y - d, y + d, z + .06, z + .72, s.ton(COUL["planche"], .15) * .8, "xXyY")
        s.b("voie_roche", x - d + .05, x + d - .05, y - d + .05, y + d - .05, z + .6, z + .64, (.05, .038, .026), "Z")
        for zz in (.12, .56):
            s.b("voie_metal", x - d - .012, x + d + .012, y - d - .012, y + d + .012, z + zz, z + zz + .06, COUL["fer"])
        for a in (-d, d):
            for b in (-d, d):
                s.b("voie_bois", x + a - .06, x + a + .06, y + b - .06, y + b + .06, z, z + .8, s.ton(COUL["charpente"]), "xXyYZ")
        H, n = rng.uniform(1.9, 2.5), 9
        u = rng.uniform(-.1, .1, 2)
        for k in range(n):                                                     # stipe : anneaux évasés, comme les bases de palmes coupées
            p, q = k / n, (k + 1) / n
            s.cyl("voie_bois", (x + u[0] * p, y + u[1] * p, z + .6 + H * p), (x + u[0] * q, y + u[1] * q, z + .6 + H * q + .02), .1 - .02 * p, .135 - .02 * p, 8,
                  s.ton(COUL["ecorce"], .25) * 1.2)
        top = (x + u[0], y + u[1], z + .58 + H)
        s.palmier(*top, 1.75, 20)
        F, c = [], []
        for k in range(16):
            t, e, bas = k * 2.4 + rng.uniform(-.2, .2), rng.uniform(.17, .27), rng.uniform(.22, .55)
            v, w, o = np.array((math.cos(t), math.sin(t), 0)), np.array((-math.sin(t), math.cos(t), 0)), np.array(top) - UP * rng.uniform(0, .18)
            b, m = o + v * e - UP * .12, w * rng.uniform(-.06, .06)
            F += [[o - w * .01, o + w * .01, b + w * .045, b - w * .045], [b - w * .045, b + w * .045, b + v * .02 + m + w * .008 - UP * bas, b + v * .02 + m - w * .008 - UP * bas]]
            c += [s.ton((.175, .125, .060), .3)] * 2
        s.deux_faces("voie_peinture", F, np.array(c))
        s.col(x - d, x + d, y - d, y + d, z, z + 2.6)

    def allee(s, xa, y1):
        """Allée de service en coquilles d'huîtres broyées, de la rue au quai de chargement : deux ornières, bords rongés par l'herbe."""
        rng, L = s.rng, s.L
        xs, ys = np.array((25.75, 27.4, 28.4, 29.3, 31.2, 32.2, 33.1, 34.6, 36.6)), np.linspace(20.8, 31.7, 9)
        bord = rng.uniform(-.28, .28, (len(ys), 2))
        Z = np.array([[L.sol(x, y) + (.0 if i in (0, len(xs) - 1) else .075) - (.035 if i in (2, 6) else 0) for i, x in enumerate(xs)] for y in ys])
        F, K, U = [], [], []
        for j in range(len(ys) - 1):
            for i in range(len(xs) - 1):
                p = [(xs[a] + (bord[b, 0] if a == 0 else bord[b, 1] if a == len(xs) - 1 else 0), ys[b], Z[b, a]) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
                F.append(p)
                U.append([(q[0] * 2.6, q[1] * 2.6) for q in p])
                K.append(s.ton(C["coquille"], .08) * (.84 if i in (2, 5) else 1.0 if 0 < i < len(xs) - 2 else .88))
        s.quads("voie_ballast", F, np.array(K), UP, np.array(U))
        pieds = [(x + rng.uniform(-.25, .25), y) for x in (25.75, 36.6, 30.25) for y in np.arange(21, 31.6, .45) if rng.uniform() < .75]
        vg.touffes(s.M, [L(x, y, L.sol(x, y) + .03) for x, y in pieds], rng, 6)

    def banc_ville(s, x, y, z):
        c = s.ton(COUL["planche"], .15)
        for k in range(4):
            s.b("voie_bois", x - .9, x + .9, y - .26 + k * .13, y - .15 + k * .13, z + .43, z + .47, c, "xXyYZ")
        for a in (-.7, .7):
            s.b("voie_pierre", x + a - .09, x + a + .09, y - .24, y + .24, z, z + .43, C["dalle"], "xXyY")
        s.col(x - .9, x + .9, y - .28, y + .28, z, z + .47)

    def reverbere(s, x, y, z):
        """Réverbère de fonte à cinq globes."""
        c = np.asarray(C["colonne"]) * .75
        for z0, z1, r0, r1 in ((0, .22, .27, .27), (.22, .42, .2, .15), (.42, 1.0, .12, .1), (1.0, 1.1, .15, .15), (1.1, 3.1, .07, .05), (3.1, 3.25, .11, .11)):
            s.cyl("voie_peinture", (x, y, z + z0), (x, y, z + z1), r0, r1, 10, c, "b" if r0 == r1 else "")

        def globe(gx, gy, gz, r):
            s.cyl("voie_peinture", (gx, gy, gz - r * 1.35), (gx, gy, gz - r * .8), .04, r * .55, 6, c)
            for a, b in ((-.9, -.5), (-.5, 0), (0, .5), (.5, .9)):
                s.cyl("voie_glace", (gx, gy, gz + a * r), (gx, gy, gz + b * r), r * math.sqrt(1 - a * a), r * math.sqrt(1 - b * b), 8, C["globe"], "b" if b > .8 else "")
        globe(x, y, z + 3.62, .22)
        for t in math.pi / 4 + np.arange(4) * math.pi / 2:
            u = np.array((math.cos(t), math.sin(t)))
            p = [(0, 2.75), (.22, 2.62), (.42, 2.7), (.45, 2.86)]
            for (d0, h0), (d1, h1) in zip(p[:-1], p[1:]):
                s.barre("voie_peinture", (*(u * d0 + (x, y)), z + h0), (*(u * d1 + (x, y)), z + h1), .035, .035, c)
            globe(x + u[0] * .45, y + u[1] * .45, z + 3.08, .165)
        s.col(x - .2, x + .2, y - .2, y + .2, z, z + 3)

    def boite_lettres(s, x, y, z):
        """Boîte aux lettres des années 20, vert olive, sur pieds."""
        c = (.045, .06, .025)
        for a in (-.2, .2):
            for b in (-.17, .17):
                s.b("voie_metal", x + a - .025, x + a + .025, y + b - .025, y + b + .025, z, z + .3, c, "xXyY")
        s.b("voie_metal", x - .25, x + .25, y - .22, y + .22, z + .3, z + 1.05, c, "xXyYz")
        A = [(y + .22 * math.cos(v), z + 1.05 + .24 * math.sin(v)) for v in np.linspace(0, math.pi, 7)]
        s.quads("voie_metal", [[(x - .25, *A[i]), (x + .25, *A[i]), (x + .25, *A[i + 1]), (x - .25, *A[i + 1])] for i in range(6)], c, UP)
        for sx in (-1, 1):
            s.quads("voie_metal", [[(x + sx * .25, y, z + 1.05), (x + sx * .25, *A[i]), (x + sx * .25, *A[i + 1])] for i in range(6)], c, (sx, 0, 0))
        P = s.face("ar", 0, 0, 0, y + .22)
        s.ecrit(P, "MAIL", -x, z + .8, .005, .14, C["papier"])
        s.col(x - .25, x + .25, y - .22, y + .22, z, z + 1.25)

    def abreuvoir(s, x, y, z):
        for a in (-.75, .75):
            s.b("voie_pierre", x + a - .12, x + a + .12, y - .26, y + .26, z, z + .32, COUL["pierre"], "xXyY")
        c = s.ton(C["dalle"])
        for q in ((x - 1.1, x + 1.1, y - .34, y - .24), (x - 1.1, x + 1.1, y + .24, y + .34), (x - 1.1, x - 1.0, y - .24, y + .24), (x + 1.0, x + 1.1, y - .24, y + .24)):
            s.b("voie_pierre", *q, z + .3, z + .78, c)
        s.b("voie_glace", x - 1.0, x + 1.0, y - .24, y + .24, z + .3, z + .68, (.03, .06, .06), "zZ")
        s.col(x - 1.1, x + 1.1, y - .34, y + .34, z, z + .78)

    # ------------------------------------------------ marchandises, passage, clôtures
    def fret(s):
        """Halle de bois au bout droit : quai de chargement côté cour, portes roulantes, grue à main."""
        rng, L = s.rng, s.L
        x0, x1, y0, y1, h, p = 26.0, 35.6, Y_QUAI + .05, 17.4, 3.9, .55
        zs = min(L.sol(x, y) for x in (x0, x1) for y in (y0, 20)) - .3
        cx, cy, dx, dy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
        bois, vert = np.asarray(C["boiserie"]), np.asarray(C["volet"])
        for f, a0, a1 in (("av", x0, x1), ("ar", -x1, -x0), ("d", y0, y1), ("g", -y1, -y0)):
            P, mil = s.face(f, x0, x1, y0, y1), (a0 + a1) / 2
            long = f in ("av", "ar")
            vides = [(mil - 1.3, mil + 1.3, 0, 2.7)] if long else []
            vg.planches_mur(s.M, P, a0, a1, 0, h, rng, np.array((.24, .08, .044)), vides, .4, True, "voie_peinture", None if long else lambda a: h + p * (dy - abs(a - mil)) - .16)
            s.mac(P, [(a0, zs), (a1, zs), (a1, .02), (a0, .02)], np.asarray(C["brique"]) * .7, "brique", .03)
            for a in (a0, a1):
                s.baton(P, a - .1, a + .1, 0, h - .17, .06, 0, bois * .85)
            if long:
                d = mil + (.9 if f == "ar" else 0)                                   # porte roulante, entrouverte côté cour
                s.pan(P, mil - 1.3, mil + 1.3, 0, 2.7, -.12, (.012, .010, .008))
                for i in range(9):
                    g = d - 1.35 + i * .3
                    s.baton(P, g + .005, g + .295, .04, 2.78, .09, .05, s.ton(vert * 1.2, .2))
                for z in (.35, 2.3):
                    s.baton(P, d - 1.35, d + 1.35, z, z + .15, .12, .09, vert)
                s.baton(P, mil - 1.5, mil + 2.9, 2.84, 2.9, .13, .03, COUL["fer"], "voie_metal", True)
                s.baton(P, mil - 1.35, mil + 1.35, 3.02, 3.43, .05, 0, bois, bouts=True)
                s.ecrit(P, "FREIGHT", mil, 3.225, .056, .3, COUL["noir"])
            else:
                s.baton(P, mil - .45, mil + .45, h + .15, h + .95, .06, 0, bois, bouts=True)
                for k in range(5):
                    s.baton(P, mil - .38, mil + .38, h + .22 + k * .14, h + .33 + k * .14, .08, .06, vert * 1.3)
        hh = math.hypot(1, p)
        for sy in (-1, 1):
            y, ze = cy + sy * (dy + .8), h - .8 * p
            s.versant((cx, y, ze), (1, 0, 0), np.array((0, -sy, p)) / hh, (dy + .8) * hh, lambda t: -dx - .6, lambda t: dx + .6)
            for sx in (-1, 1):
                x = cx + sx * (dx + .6)
                s.barre("voie_peinture", (x, y, ze - .02), (x, cy, h + dy * p - .02), .05, .2, bois)
            Pf = s.face("av" if sy < 0 else "ar", x0, x1, y0, y1)
            for a in np.arange(x0 + .4, x1, 1.45):
                if abs(a - cx) > 1.5:                                               # l'enseigne reste dégagée
                    s.console(Pf, a if sy < 0 else -a, h - .46, .7, .5, COUL["charpente"])
            s.gouttiere((cx - dx - .6, y + sy * .06, ze), (cx + dx + .6, y + sy * .06, ze))
        s.faitieres((cx - dx - .6, cy, h + dy * p + .06), (cx + dx + .6, cy, h + dy * p + .06))
        s.col(x0, x1, y0, y1, zs, h)
        # quai de chargement en madriers
        for x in np.arange(x0, x1 - .05, .3):
            s.b("voie_bois", x + .006, x + .294, y1 + .03, 20.6, -.08, 0, s.ton(COUL["planche"], .25), "YZ")
        for y in (y1 + .3, 20.4):
            s.b("voie_bois", x0, x1, y - .1, y + .1, -.32, -.08, COUL["charpente"], "xXyY")
            for x in np.linspace(x0 + .15, x1 - .15, 6):
                s.b("voie_bois", x - .12, x + .12, y - .12, y + .12, zs, -.08, COUL["charpente"], "xXyY")
        s.col(x0, x1, y1, 20.6, zs, 0)
        for k in range(1, 5):
            z = zs * k / 5
            s.b("voie_bois", x1 + .32 * (k - 1), x1 + .32 * k + .02, 18.0, 19.6, z - .08, z, s.ton(COUL["planche"]))
        s.col_pente([(x1, 18, 0), (x1 + 1.7, 18, zs + .2), (x1 + 1.7, 19.6, zs + .2), (x1, 19.6, 0)])
        s.grue(34.2, 22.4, zs)
        for x, y in ((26.6, 18.3), (27.35, 18.2), (27.0, 18.95)):
            vg.tonneau(s.M, L(x, y, 0), rng)
        s.balles(28.4, 18.4, 8, rng)
        vg.caisses(s.M, s.ici(34.2, 18.4), 0, 0, 2, rng)

    def passage(s):
        """Entre l'aile et la halle : marches, allée dallée, portique « TO TRAINS » ; grilles au fond du quai découvert."""
        L = s.L
        n, zg = 5, L.sol(23.7, 13) + .05
        for k in range(1, n):
            z = zg * k / n
            s.b("voie_pierre", 21.9, 25.7, Y_QUAI + .32 * (k - 1), Y_QUAI + .32 * k + .03, z - .4, z, s.ton(C["dalle"]), "xXYZ")
        s.col_pente([(21.9, Y_QUAI, 0), (25.7, Y_QUAI, 0), (25.7, Y_QUAI + 1.6, zg), (21.9, Y_QUAI + 1.6, zg)])
        for y in np.arange(Y_QUAI + 1.6, YL + .2, 1.55):
            a, c = L.sol(23.7, y) + .05, L.sol(23.7, y + 1.5) + .05
            s.quads("voie_pierre", [[(22.3, y, a), (25.2, y, a), (25.2, y + 1.52, c), (22.3, y + 1.52, c)]], s.ton(C["dalle"], .12) * .85, UP)
        y, fo = 19.4, C["colonne"]
        zg = L.sol(23.7, y)
        for x in (22.15, 25.35):
            s.cyl("voie_peinture", (x, y, zg), (x, y, zg + 2.9), .09, .07, 10, fo)
            s.cyl("voie_peinture", (x, y, zg), (x, y, zg + .35), .16, .12, 10, fo, "b")
            s.cyl("voie_peinture", (x, y, zg + 2.9), (x, y, zg + 3.15), .11, .01, 8, fo, "a")
            s.col(x - .12, x + .12, y - .12, y + .12, zg, zg + 2.9)
        for e, f in ((2.55, .35), (2.9, 1.1)):
            p = [(23.75 - 1.6 * math.cos(v), y, zg + e + f * math.sin(v)) for v in np.linspace(0, math.pi, 9)]
            for a, c in zip(p[:-1], p[1:]):
                s.barre("voie_peinture", a, c, .05, .05, fo)
        s.b("voie_peinture", 22.65, 24.85, y - .03, y + .03, zg + 3.0, zg + 3.36, C["volet"])
        s.ecrit(s.face("ar", 0, 0, 0, y), "TO TRAINS", -23.75, zg + 3.18, .034, .24, C["moulure"])
        s.ecrit(s.face("av", 0, 0, y, 0), "TO THE CITY", 23.75, zg + 3.18, .034, .24, C["moulure"], largeur=2.0)
        yb = s.y_bout - .08
        s.grille([(-X_QUAI, yb), (-30, yb), (-30, Y_QUAI - .1), (-XW - .1, Y_QUAI - .1)], 0, 1.05, 2.0)
        s.col(-30, -XW, Y_QUAI - .15, Y_QUAI, 0, 1.1)
        s.col(-X_QUAI, -30, yb - .05, yb + .05, 0, 1.1)
        s.col(-30.05, -29.95, yb, Y_QUAI, 0, 1.1)

    def grue(s, x, y, z0):
        """Grue de cour à main : fût, flèche, tirants, treuil, crochet."""
        c, z = np.array((.05, .055, .05)), z0 + .75
        s.cyl("voie_pierre", (x, y, z0), (x, y, z), .75, .7, 14, COUL["pierre"], "b")
        s.col(x - .7, x + .7, y - .7, y + .7, z0, z0 + 3)
        s.cyl("voie_metal", (x, y, z), (x, y, z + 3.4), .16, .11, 10, c, "b")
        bx, by, bz = x - 2.4, y - 1.6, z + 3.9
        s.barre("voie_bois", (x, y, z + .7), (bx, by, bz), .2, .22, COUL["charpente"], "xXyYzZ")
        for d in (-.09, .09):
            s.barre("voie_metal", (x + d, y - d, z + 3.3), (bx + d, by - d, bz), .03, .03, c)
        s.cyl("voie_metal", (bx - .04, by + .06, bz), (bx + .04, by - .06, bz), .16, .16, 10, c, "ab")
        s.barre("voie_metal", (bx, by, bz - .1), (bx, by, z + 1.75), .02, .02, c)
        s.b("voie_metal", bx - .08, bx + .08, by - .05, by + .05, z + 1.5, z + 1.78, c)
        s.barre("voie_metal", (bx, by, z + 1.5), (bx, by, z + 1.28), .04, .04, c)
        s.cyl("voie_metal", (x - .1, y - .35, z + .95), (x - .1, y + .35, z + .95), .2, .2, 10, COUL["rouille"], "ab")
        s.cyl("voie_metal", (x - .1, y + .36, z + .95), (x - .1, y + .42, z + .95), .36, .36, 16, c, "ab")
        s.barre("voie_metal", (x - .1, y + .42, z + .95), (x - .1, y + .5, z + 1.45), .04, .04, c)

    def bouts(s):
        """Enseignes de quai, lampes, château d'eau (à l'opposé du passage à niveau), sémaphores."""
        for x, y in ((-33.2, 5.3), (33.2, 9.3)):
            s.b("voie_peinture", x - 1.7, x + 1.7, y - .035, y + .035, 1.97, 2.53, C["volet"], "yY")
            for x0, x1, z0, z1 in ((-1.77, 1.77, 1.9, 1.97), (-1.77, 1.77, 2.53, 2.6), (-1.77, -1.7, 1.97, 2.53), (1.7, 1.77, 1.97, 2.53)):
                s.b("voie_peinture", x + x0, x + x1, y - .055, y + .055, z0, z1, C["moulure"])
            for a in (-1.5, 1.5):
                s.b("voie_bois", x + a - .07, x + a + .07, y - .07, y + .07, -.02, 1.9, COUL["charpente"], "xXyY")
            for f, sg in (("av", 1), ("ar", -1)):
                s.ecrit(s.face(f, 0, 0, y - .036, y + .036), "NEW ORLEANS", sg * x, 2.25, .001, .37, C["moulure"], largeur=3.1)
        for x, y in ((-35.4, 5.3), (35.4, 9.3), (-31.0, 5.3), (31.0, 9.3)):
            vg.lampe(s.M, s.ici(x, y), 0, 0, s.rng)
            s.col(x - .1, x + .1, y - .1, y + .1, 0, 3)
        vg.chateau_eau(s.M, s.Mc, s.r, -39.7 * s.r.cote, s.rng, 5.0)
        for sens in (-1, 1):
            vg.semaphore(s.M, s.Mc, s.r, sens * 42.8, sens, s.rng)


def sans_vides(M):
    """Quadrilatères dont deux coins se touchent : ramenés à un triangle ; facettes sans surface : retirées."""
    aire = lambda a, b, c: np.linalg.norm(np.cross(b - a, c - a), axis=1) > 2e-7
    for lots in M.lots.values():
        neufs = []
        for P, uv, C in lots:
            if P.shape[1] == 3:
                ok = aire(P[:, 0], P[:, 1], P[:, 2])
                neufs.append((P[ok], uv[ok], C[ok]))
                continue
            t1, t2 = aire(P[:, 0], P[:, 1], P[:, 2]), aire(P[:, 0], P[:, 2], P[:, 3])
            neufs.append((P[t1 & t2], uv[t1 & t2], C[t1 & t2]))
            for sel, i in ((t1 & ~t2, [0, 1, 2]), (t2 & ~t1, [0, 2, 3])):
                if sel.any():
                    neufs.append((P[sel][:, i], uv[sel][:, i], C[sel]))
        lots[:] = [l for l in neufs if len(l[0])]


def gare(g, chemin, sol):
    s = Gare(g, chemin, sol)
    s.quai()
    s.murs()
    s.toits()
    s.arcade()
    s.marquise()
    s.salle()
    s.parvis()
    s.fret()
    s.passage()
    s.vie_du_quai()
    s.bouts()
    sans_vides(s.M)
    return s.M, s.Mc
