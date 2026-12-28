"""Primitives de maillage de la voie (numpy seul : utilisables dans Blender comme dans tools/voie_controle.py).

Un Maillage range des facettes par emplacement de matière ; chaque coin a son UV en mètres, chaque facette sa couleur « Col »
(couleur de base linéaire). Orientation : sens direct vu de l'extérieur.
"""
import math

import numpy as np

MATIERES = ("voie_ballast", "voie_bois", "voie_metal", "voie_pierre", "voie_suie", "voie_roche", "voie_toit", "voie_peinture", "voie_glace")

COUL = {
    "ballast": (0.165, 0.148, 0.128), "traverse": (0.085, 0.052, 0.030), "charpente": (0.135, 0.075, 0.038), "planche": (0.20, 0.125, 0.062),
    "rouille": (0.095, 0.047, 0.027), "acier": (0.36, 0.34, 0.32), "fer": (0.040, 0.038, 0.037), "fer_rouge": (0.135, 0.040, 0.025),
    "pierre": (0.285, 0.250, 0.200), "pierre_claire": (0.37, 0.33, 0.27), "mortier": (0.17, 0.155, 0.13), "suie": (0.016, 0.014, 0.013),
    "roche": (0.150, 0.132, 0.112), "bardeau": (0.070, 0.047, 0.032), "tole_rouge": (0.14, 0.045, 0.03), "creme": (0.60, 0.51, 0.33),
    "vert": (0.040, 0.092, 0.062), "blanc": (0.72, 0.70, 0.63), "noir": (0.012, 0.012, 0.012), "vitre": (0.028, 0.042, 0.050),
    "glace": (0.50, 0.68, 0.78), "sciure": (0.42, 0.27, 0.12), "charbon": (0.014, 0.014, 0.016), "minerai": (0.135, 0.105, 0.09),
    "ecorce": (0.075, 0.048, 0.030), "coupe": (0.36, 0.22, 0.10), "peau": (0.23, 0.14, 0.075), "foin": (0.42, 0.31, 0.11), "toile": (0.34, 0.28, 0.18),
}

UP = np.array((0.0, 0.0, 1.0))


def alea(*cles):
    """Générateur reproductible à partir de nombres et de mots."""
    h = 1469598103934665603
    for c in cles:
        for o in str(c).encode():
            h = ((h ^ o) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return np.random.default_rng(h)


def hasard(k, sel=0):
    """Nombres 0..1 reproductibles, un par entier de k (tableau)."""
    x = np.sin(np.asarray(k, np.float64) * 127.1 + sel * 311.7 + 0.123) * 43758.5453
    return x - np.floor(x)


def teinte(col, n, rng, amp=0.18):
    """n couleurs autour de col : même teinte, clarté variable."""
    c = np.tile(np.asarray(col, float), (n, 1))
    return c * (1 + rng.uniform(-amp, amp, (n, 1))) * (1 + rng.uniform(-amp * 0.25, amp * 0.25, (n, 3)))


class Maillage:
    def __init__(s):
        s.lots = {}                       # matière -> [(P (m,k,3), UV (m,k,2), C (m,3))]
        s.textes = []                     # (texte, centre, droite, haut, taille, matière, couleur)

    # ------------------------------------------------ bases
    def faces(s, mat, P, col, uv=None):
        P = np.asarray(P, float)
        if not len(P):
            return
        m = len(P)
        C = np.broadcast_to(np.asarray(col, float), (m, 3)).copy()
        if uv is None:
            n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
            a = np.abs(n)
            axe = np.where((a[:, 2] >= a[:, 0]) & (a[:, 2] >= a[:, 1]), 2, np.where(a[:, 0] >= a[:, 1], 0, 1))
            uv = np.empty(P.shape[:2] + (2,))
            for k, (i, j) in enumerate(((1, 2), (0, 2), (0, 1))):
                sel = axe == k
                uv[sel, :, 0], uv[sel, :, 1] = P[sel, :, i], P[sel, :, j]
        s.lots.setdefault(mat, []).append((P, np.asarray(uv, float), C))

    def triangles(s):
        return sum(len(P) * (P.shape[1] - 2) for l in s.lots.values() for P, _, _ in l)

    def sommets(s):
        l = [P.reshape(-1, 3) for v in s.lots.values() for P, _, _ in v]
        return np.concatenate(l) if l else np.zeros((0, 3))

    def facettes(s):
        """Toutes les facettes en triangles (n, 3, 3), pour les contrôles."""
        res = []
        for v in s.lots.values():
            for P, _, _ in v:
                for k in range(1, P.shape[1] - 1):
                    res.append(P[:, [0, k, k + 1]])
        return np.concatenate(res) if res else np.zeros((0, 3, 3))

    def tout(s):
        """{matière: (P par taille de facette...)} rassemblé pour l'export."""
        res = {}
        for mat, l in s.lots.items():
            for P, uv, C in l:
                res.setdefault((mat, P.shape[1]), []).append((P, uv, C))
        return {k: tuple(np.concatenate([q[i] for q in v]) for i in range(3)) for k, v in res.items()}

    def fondre(s, autre):
        for mat, l in autre.lots.items():
            s.lots.setdefault(mat, []).extend(l)
        s.textes += autre.textes

    # ------------------------------------------------ boîtes
    def boites(s, mat, C, X, Y, Z, col, faces="xXyYzZ", retrait=0.0):
        """n boîtes : centres C (n,3), demi-vecteurs X, Y, Z (n,3). faces : x/X = côté -X/+X, etc. UV le long de la plus grande arête."""
        C, X, Y, Z = (np.atleast_2d(np.asarray(a, float)).copy() for a in (C, X, Y, Z))
        n = max(len(C), len(X), len(Y), len(Z))
        C, X, Y, Z = (np.broadcast_to(a, (n, 3)) for a in (C, X, Y, Z))
        if not n:
            return
        gauche = np.sum(np.cross(X, Y) * Z, axis=1) < 0
        X = np.where(gauche[:, None], -X, X)
        coin = lambda i, j, k: C + i * X + j * Y + k * Z
        F = {"X": ((1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)), "x": ((-1, 1, -1), (-1, -1, -1), (-1, -1, 1), (-1, 1, 1)),
             "Y": ((1, 1, -1), (-1, 1, -1), (-1, 1, 1), (1, 1, 1)), "y": ((-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)),
             "Z": ((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)), "z": ((-1, 1, -1), (1, 1, -1), (1, -1, -1), (-1, -1, -1))}
        col = np.broadcast_to(np.asarray(col, float), (n, 3))
        lx = np.stack([np.linalg.norm(a, axis=1) for a in (X, Y, Z)], 1)
        axes = np.stack([X, Y, Z], 1) / np.maximum(lx, 1e-9)[:, :, None]
        ordre = np.argsort(-lx, axis=1, kind="stable")
        r = np.arange(n)
        g1, g2, g3 = (axes[r, ordre[:, k]] for k in range(3))
        dec = (hasard(np.arange(n) + C[:, 0].round(2) * 7.3, 5) * 3.0)[:, None]
        for f in faces:
            P = np.stack([coin(*c) for c in F[f]], 1)
            u, v, w = (np.einsum("nkj,nj->nk", P, g) for g in (g1, g2, g3))
            bout = (ordre[:, 0] == "xyz".index(f.lower()))[:, None]              # le petit bout, en travers de la grande arête : sinon la photo s'y étire en rayures
            u, v = np.where(bout, v, u) + dec, np.where(bout, w, v + w)
            s.faces(mat, P, col, np.stack([u, v], 2))

    def boite(s, mat, c, lx, ly, lz, col, x=(1, 0, 0), y=None, z=None, faces="xXyYzZ"):
        """Une boîte de dimensions (lx, ly, lz) ; x = direction de la longueur."""
        x = np.asarray(x, float)
        x = x / np.linalg.norm(x)
        if z is None:
            z = UP
        z = np.asarray(z, float)
        y = np.cross(z, x) if y is None else np.asarray(y, float)
        y = y / np.linalg.norm(y)
        z = np.cross(x, y)
        s.boites(mat, c, x * lx / 2, y * ly / 2, z * lz / 2, col, faces)

    def poutres(s, mat, P0, P1, larg, ep, col, faces="yYzZ", ref=UP):
        """Poutres de section larg x ep de P0 à P1 (n, 3)."""
        P0, P1 = np.atleast_2d(np.asarray(P0, float)), np.atleast_2d(np.asarray(P1, float))
        if not len(P0):
            return
        d = P1 - P0
        L = np.linalg.norm(d, axis=1)
        x = d / np.maximum(L, 1e-9)[:, None]
        y = np.cross(np.broadcast_to(ref, x.shape), x)
        ny = np.linalg.norm(y, axis=1)
        y = np.where((ny < 1e-3)[:, None], np.cross(np.broadcast_to((0.0, 1.0, 0.0), x.shape), x), y)
        y /= np.linalg.norm(y, axis=1)[:, None]
        z = np.cross(x, y)
        s.boites(mat, (P0 + P1) / 2, x * (L / 2)[:, None], y * larg / 2, z * ep / 2, col, faces)

    def poutre(s, mat, p0, p1, larg, ep, col, faces="xXyYzZ"):
        s.poutres(mat, p0, p1, larg, ep, col, faces)

    # ------------------------------------------------ profils le long d'un chemin
    def nappe(s, mat, R, col, ferme=False, uv=None):
        """R (n, k, 3) : n sections de k points. Normale = (le long des sections) x (le long du profil)."""
        R = np.asarray(R, float)
        if ferme:
            R = np.concatenate([R, R[:, :1]], 1)
        n, k = R.shape[:2]
        if n < 2 or k < 2:
            return
        P = np.stack([R[:-1, :-1], R[1:, :-1], R[1:, 1:], R[:-1, 1:]], 2).reshape(-1, 4, 3)
        col = np.asarray(col, float)
        if col.ndim == 2 and len(col) == k - 1:               # une couleur par bande du profil
            col = np.tile(col, (n - 1, 1))
        elif col.ndim == 3:
            col = col.reshape(-1, 3)
        if uv is None:
            u = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(R[:, 0], axis=0), axis=1))]) + R[0, 0, 0]
            v = np.concatenate([np.zeros((n, 1)), np.cumsum(np.linalg.norm(np.diff(R, axis=1), axis=2), 1)], 1)
            U = np.broadcast_to(u[:, None], (n, k))
            G = np.stack([U, v], 2)
        else:
            G = uv
        uvP = np.stack([G[:-1, :-1], G[1:, :-1], G[1:, 1:], G[:-1, 1:]], 2).reshape(-1, 4, 2)
        s.faces(mat, P, col, uvP)

    # ------------------------------------------------ cylindres, rochers, tas
    def cylindre(s, mat, p0, p1, r0, r1=None, n=8, col=(0.5, 0.5, 0.5), bouts="ab", col_bouts=None):
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
        r1 = r0 if r1 is None else r1
        x = p1 - p0
        x = x / np.linalg.norm(x)
        a = np.cross(x, UP if abs(x[2]) < 0.9 else (1.0, 0.0, 0.0))
        a = a / np.linalg.norm(a)
        b = np.cross(x, a)
        t = np.linspace(0, 2 * math.pi, n + 1)
        c = np.cos(t)[:, None] * a + np.sin(t)[:, None] * b
        r_a, r_b = p0 + c * r0, p1 + c * r1
        P = np.stack([r_a[:-1], r_a[1:], r_b[1:], r_b[:-1]], 1)
        L = float(np.linalg.norm(p1 - p0))
        u = t * max(r0, r1)
        uv = np.stack([np.stack([u[:-1], np.zeros(n)], 1), np.stack([u[1:], np.zeros(n)], 1),
                       np.stack([u[1:], np.full(n, L)], 1), np.stack([u[:-1], np.full(n, L)], 1)], 1)
        s.faces(mat, P, col, uv)
        cb = col if col_bouts is None else col_bouts
        if "a" in bouts and r0 > 1e-4:
            s.faces(mat, np.stack([np.broadcast_to(p0, (n, 3)), r_a[1:], r_a[:-1]], 1), cb)
        if "b" in bouts and r1 > 1e-4:
            s.faces(mat, np.stack([np.broadcast_to(p1, (n, 3)), r_b[:-1], r_b[1:]], 1), cb)

    def rochers(s, centres, rayons, rng, mat="voie_roche", col=COUL["roche"], aplati=0.7):
        """Blocs irréguliers à 20 facettes."""
        phi = (1 + 5 ** 0.5) / 2
        V = np.array([(-1, phi, 0), (1, phi, 0), (-1, -phi, 0), (1, -phi, 0), (0, -1, phi), (0, 1, phi), (0, -1, -phi), (0, 1, -phi),
                      (phi, 0, -1), (phi, 0, 1), (-phi, 0, -1), (-phi, 0, 1)], float)
        V /= np.linalg.norm(V, axis=1)[:, None]
        F = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
                      (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)])
        tous, cols = [], []
        for c, r in zip(centres, rayons):
            v = V * rng.uniform(0.65, 1.35, (12, 1)) * np.array((1, rng.uniform(0.7, 1.3), aplati)) * r
            a = rng.uniform(0, 6.28)
            R = np.array(((math.cos(a), -math.sin(a), 0), (math.sin(a), math.cos(a), 0), (0, 0, 1)))
            tous.append((v @ R.T + c)[F])
            cols.append(teinte(col, 20, rng, 0.15))
        if tous:
            s.faces(mat, np.concatenate(tous), np.concatenate(cols))

    def tas(s, mat, c, rx, ry, h, col, rng, n=14, anneaux=4, bruit=0.12):
        """Tas conique bosselé (charbon, minerai, sciure, foin)."""
        t = np.linspace(0, 2 * math.pi, n + 1)
        R = []
        for k in range(anneaux + 1):
            f = k / anneaux
            r = (1 - f) * (1 + (rng.uniform(-bruit, bruit, n)))
            z = h * (f ** 0.9) * (1 + rng.uniform(-bruit, bruit, n) * (f > 0))
            r, z = np.append(r, r[0]), np.append(z, z[0])
            if k == anneaux:
                z[:] = h
                r[:] = 0.02
            R.append(np.stack([c[0] + np.cos(t) * r * rx, c[1] + np.sin(t) * r * ry, c[2] + z], 1))
        R = np.array(R)                      # (anneaux, n+1, 3)
        P = np.stack([R[:-1, :-1], R[:-1, 1:], R[1:, 1:], R[1:, :-1]], 2).reshape(-1, 4, 3)
        s.faces(mat, P, teinte(col, len(P), rng, 0.22))

    def texte(s, texte, centre, droite, haut, taille, col=COUL["noir"], mat="voie_peinture", largeur=None):
        """Texte en relief (fait par Blender) : centre, axes « droite » et « haut » de la plaque, hauteur des lettres."""
        d = np.asarray(droite, float)
        h = np.asarray(haut, float)
        s.textes.append((str(texte), np.asarray(centre, float), d / np.linalg.norm(d), h / np.linalg.norm(h), float(taille), mat,
                         tuple(col), largeur))


# ------------------------------------------------------------------ maçonnerie
def assises(M, P, a0, a1, z0, z1, rng, assise=0.45, bloc=(0.7, 1.5), saillie=0.07, col=COUL["pierre"], exclu=None, haut=None,
            bas=None, joint=0.025, biseau=0.04, mat="voie_pierre", fond=True, couronne=None, coupes=(), ton=None, chants=(0, 1, 2, 3)):
    """Mur en pierres à bossage. P(a, z, prof) -> points (n, 3) : a le long du mur (vers la droite vu de face), prof > 0 vers le spectateur.
    haut(a) / bas(a) : profils du mur (défaut z1 / z0). exclu(z) -> (a_gauche, a_droite) : ouverture à cette hauteur, ou None.
    couronne : épaisseur d'une dalle de couronnement en saillie posée sur le profil « haut ».
    coupes : abscisses a où les pierres sont forcément coupées (marches du profil). ton(a, z) -> (n, 3) : patine."""
    haut = haut or (lambda a: np.full(np.shape(a), float(z1)))
    bas = bas or (lambda a: np.full(np.shape(a), float(z0)))
    fronts, dos = [], []
    nz = max(1, int(math.ceil((z1 - z0) / assise - 1e-6)))
    hz = (z1 - z0) / nz
    for k in range(nz):
        za, zb = z0 + k * hz, z0 + (k + 1) * hz
        a = a0 - rng.uniform(0, bloc[0])
        while a < a1:
            b = a + rng.uniform(*bloc)
            for c in coupes:
                if a + 0.02 < c < b:
                    b = c
                    break
            ga, gb = max(a, a0), min(b, a1)
            a = b
            if gb - ga < 0.12:
                continue
            morceaux = [(ga, gb, ga, gb)]                                  # (gauche bas, droite bas, gauche haut, droite haut)
            if exclu:
                e0, e1 = exclu(za), exclu(min(zb, z1))
                if e0 or e1:
                    e0 = e0 or ((e1[0] + e1[1]) / 2,) * 2
                    e1 = e1 or ((e0[0] + e0[1]) / 2,) * 2
                    morceaux = []
                    if ga < max(e0[0], e1[0]):
                        d0, d1 = min(gb, e0[0]), min(gb, e1[0])
                        if d0 - ga > 0.05 or d1 - ga > 0.05:
                            morceaux.append((ga, max(d0, ga + 0.02), ga, max(d1, ga + 0.02)))
                    if gb > min(e0[1], e1[1]):
                        g0, g1 = max(ga, e0[1]), max(ga, e1[1])
                        if gb - g0 > 0.05 or gb - g1 > 0.05:
                            morceaux.append((min(g0, gb - 0.02), gb, min(g1, gb - 0.02), gb))
            for q0, q1, r0, r1 in morceaux:
                m = (q0 + q1) / 2
                h0, h1 = haut(np.array((r0, r1)))                       # les pierres sont taillées en biseau sous les rampants
                l = float(np.max(bas(np.array((q0, m, q1)))))
                z_b = max(za, l)
                if max(float(h0), float(h1)) - z_b < 0.08:
                    continue
                h0, h1 = float(h0), float(h1)
                if min(h0, h1) < z_b + 0.02:                          # la pierre s'arrête où le rampant coupe son lit
                    f = (z_b + 0.02 - min(h0, h1)) / max(abs(h1 - h0), 1e-6)
                    if h1 < h0:
                        q1, r1 = q1 + (q0 - q1) * f, r1 + (r0 - r1) * f
                        h1 = z_b + 0.02
                    else:
                        q0, r0 = q0 + (q1 - q0) * f, r0 + (r1 - r0) * f
                        h0 = z_b + 0.02
                    if abs(q1 - q0) < 0.12:
                        continue
                t0, t1 = min(zb, h0), min(zb, h1)
                fronts.append(((q0, z_b), (q1, z_b), (r1, max(t1, z_b + 0.03)), (r0, max(t0, z_b + 0.03))))
    n = len(fronts)
    if n:
        F = np.array(fronts, float)                                         # (n, 4, 2)
        centre = F.mean(1, keepdims=True)
        dedans = F - np.sign(F - centre) * joint / 2
        inset = dedans - np.sign(dedans - centre) * biseau
        sail = saillie * rng.uniform(0.35, 1.0, n)
        ds = np.repeat(sail[:, None], 4, 1) * rng.uniform(0.85, 1.15, (n, 4))
        B = P(dedans[..., 0].ravel(), dedans[..., 1].ravel(), np.zeros(n * 4)).reshape(n, 4, 3)
        A = P(inset[..., 0].ravel(), inset[..., 1].ravel(), ds.ravel()).reshape(n, 4, 3)
        c = teinte(col, n, rng, 0.2)
        if ton:
            c = c * ton(F[..., 0].mean(1), F[..., 1].mean(1))
        M.faces(mat, A, c)
        for i in chants:                                                    # 0 dessous, 1 droite, 2 dessus, 3 gauche
            j = (i + 1) % 4
            M.faces(mat, np.stack([B[:, i], B[:, j], A[:, j], A[:, i]], 1), c * 0.92)
    if fond:                                                                # mortier derrière les joints
        na = max(1, int((a1 - a0) / (0.5 if exclu else 1.2)))
        aa = np.linspace(a0, a1, na + 1)
        for g, d in zip(aa[:-1], aa[1:]):
            m = (g + d) / 2
            h, l = float(haut(np.array([m]))[0]), float(bas(np.array([m]))[0])
            hg, hd = (float(x) for x in haut(np.array((g, d))))
            zz = [(l, h)]
            if exclu:
                zs = np.linspace(l, h, max(2, int((h - l) / 0.3) + 1))
                libre = [z for z in zs if not (exclu(z) and exclu(z)[0] - 0.05 < m < exclu(z)[1] + 0.05)]
                if len(libre) < len(zs):
                    zz = [(libre[0], libre[-1])] if len(libre) > 1 else []
            for za, zb in zz:
                if zb - za > 0.05:
                    haut_du_mur = abs(zb - h) < 1e-6
                    dos.append(((g, za), (d, za), (d, max(hd, za) if haut_du_mur else zb), (g, max(hg, za) if haut_du_mur else zb)))
        if dos:
            D = np.array(dos, float)
            M.faces(mat, P(D[..., 0].ravel(), D[..., 1].ravel(), np.zeros(D.size // 2)).reshape(-1, 4, 3), COUL["mortier"])
    if couronne:
        aa = [a0]
        for c in sorted(c for c in coupes if a0 < c < a1) + [a1]:
            while aa[-1] < c - 0.3:
                pas = rng.uniform(0.9, 1.6)
                aa.append(c if c - aa[-1] < pas + 0.4 else aa[-1] + pas)
            aa[-1] = c
        for g, d in zip(aa[:-1], aa[1:]):
            hg, hm, hd = (float(x) for x in haut(np.array((g + 0.02, (g + d) / 2, d - 0.02))))
            bosse = max(hm - (hg + hd) / 2, 0)                                  # la dalle suit la pente du mur
            hg, hd = hg + bosse, hd + bosse
            g2, d2 = g + 0.008, d - 0.008
            pts = lambda prof, dz: P(np.array((g2, d2)), np.array((hg + dz, hd + dz)), np.array((prof, prof)))
            v = np.concatenate([pts(0.18, -0.02), pts(-0.55, -0.02), pts(0.18, couronne), pts(-0.55, couronne)])
            F = ((0, 1, 5, 4), (4, 5, 7, 6), (2, 0, 4, 6), (1, 3, 7, 5), (3, 2, 6, 7), (1, 0, 2, 3))
            M.faces(mat, np.array([[v[i] for i in f] for f in F]), teinte(COUL["pierre_claire"], 1, rng, 0.1)[0])
