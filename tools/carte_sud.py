"""Zones ajoutées au sud (16 zone industrielle, 17 faubourgs, années 1920) dans la grande carte.

Appelé par carte_monde.py. Contours et fondus : monde/commun/zones_ajoutees.json. Tirages avec leur propre graine, et le
reste de la carte est calculé comme avant : ce qui était hors des deux zones ne bouge pas.

- `Sud.peindre(col)` : sol, rues, parcelles, voies de triage ;
- `Sud.implanter(veg, bati)` : retire ce qui poussait là, pose bâtiments et végétation.
"""
import math

import numpy as np
from scipy.spatial import cKDTree

from carte_blocs import ajoutees, poids_contour
from carte_bruit import fbm, lisse

GRAINE = 1926
TH = 0.06                          # orientation de la trame des faubourgs (radians)
ORI = np.array((1600.0, -3600.0))
ILOT_U, ILOT_V = 104.0, 60.0
LOT = 13.0
RIVE = (3150.0, 5250.0)            # abscisses est de la berge industrielle (avec sa transition vers la ville)
NORD = -2950.0                     # au-delà : maraîchers, une rue sur deux, en chemin de terre
# recoin entre le haut du Vieux Carré et le contour 17 : sans lui, un coin de forêt séparerait la ville du faubourg
COIN = [(2200, -3350), (2900, -3350), (3350, -3600), (3500, -3800), (3200, -3960), (2900, -3640), (2840, -3500),
        (2465, -3720), (2270, -3610)]


def C(r, g, b):
    return np.array((r, g, b), np.float32)


def dense(c, pas=4.0):
    """Ligne rééchantillonnée tous les « pas » mètres."""
    c = np.asarray(c, float)[:, :2]
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    t = np.arange(0, s[-1], pas)
    return np.column_stack([np.interp(t, s, c[:, 0]), np.interp(t, s, c[:, 1])])


class Sud:
    def __init__(s, c, types, especes):
        """c : accès à carte_monde (X, Y, eau, PAS, courbe_rive, le_long, champ_ligne, ville_poly, lignes)."""
        s.c, s.T, s.E = c, types, especes
        s.zones = {z["num"]: z for z in ajoutees()}
        s.rng = np.random.default_rng(GRAINE)
        s.B = c.courbe_rive(*RIVE)                                   # la berge, d = 0 ; l'eau commence vers d = -45
        s.Bs = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(s.B, axis=0), axis=1))])
        s.s0 = float(np.interp(3500.0, s.B[:, 0], s.Bs))             # la zone 16 commence à x = 3500
        s.routes = cKDTree(np.concatenate([dense(l) for l in c.routes]))
        s.rail = cKDTree(np.concatenate([dense(l) for l in c.rail]))
        s.gare, s.quais, s.rues, s.chemins, s.wagons = [], [], [], [], []
        s._voies()
        s._rues()

    # ------------------------------------------------------------- géométrie
    def bord(s, a, d):
        """Point à l'abscisse a de la berge industrielle, à d mètres dans les terres ; et la direction de la berge."""
        return s.c.le_long(s.B, s.Bs, a, d)

    def poids(s, pts, num):
        z = s.zones[num]
        pts = np.atleast_2d(pts)
        w = poids_contour(pts, z["contour"], z["fondu"])
        if num == 17:                                                # rempli jusqu'à la ville, jamais dedans
            w = np.maximum(w, poids_contour(pts, COIN, 90.0))
            w[poids_contour(pts, s.c.ville_poly, 0.5) >= 1.0] = 0.0
        return w

    def trame(s, u, v):
        ct, st = math.cos(TH), math.sin(TH)
        return ORI + np.array((u * ct - v * st, u * st + v * ct))

    def vers_trame(s, x, y):
        ct, st = math.cos(TH), math.sin(TH)
        x, y = x - ORI[0], y - ORI[1]
        return x * ct + y * st, -x * st + y * ct

    def sec(s, p):
        i, j = int(round((p[1] - s.c.Y0) / s.c.PAS)), int(round((p[0] - s.c.X0) / s.c.PAS))
        return 0 <= i < s.c.eau.shape[0] and 0 <= j < s.c.eau.shape[1] and bool(np.isnan(s.c.eau[i, j]))

    def a_la_ville(s, p):
        """Distance au contour du Vieux Carré."""
        q = np.asarray(s.c.ville_poly, float)
        a, b = q, np.roll(q, -1, axis=0)
        ab = b - a
        t = np.clip(((p - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-9), 0, 1)
        return float(np.linalg.norm(p - a - t[:, None] * ab, axis=1).min())

    # ------------------------------------------------------------- voies, quais, rues
    def _voies(s):
        a0, a1 = s.s0 + 120, s.s0 + 1150
        for k in range(6):
            d = 108 + k * 15
            pts = []
            for a in np.arange(a0 - k * 6, a1 + k * 4 + 1, 20):
                # aux deux bouts, les voies se réunissent sur une seule
                f = min(1.0, (a - (a0 - k * 6)) / 130, (a1 + k * 4 - a) / 130)
                f = max(0.0, f)
                p, _ = s.bord(a, 138 + (d - 138) * f * f * (3 - 2 * f))
                pts.append(p)
            s.gare.append(np.array(pts))
        # raccords : de chaque bout du faisceau à la ligne existante
        for bout in (s.gare[2][0], s.gare[2][-1]):
            _, i = s.rail.query(bout)
            q = s.rail.data[i]
            if np.linalg.norm(q - bout) < 450:
                s.gare.append(np.linspace(q, bout, 16))
        # wagons sur les voies de garage
        for k, voie in enumerate(s.gare[:6]):
            L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(voie, axis=0), axis=1))])
            a = 150.0 + 40 * s.rng.random()
            while a < L[-1] - 170:
                n = int(s.rng.integers(2, 8))
                for _ in range(n):
                    if a >= L[-1] - 150:
                        break
                    x, y = np.interp(a, L, voie[:, 0]), np.interp(a, L, voie[:, 1])
                    x2, y2 = np.interp(a + 8, L, voie[:, 0]), np.interp(a + 8, L, voie[:, 1])
                    s.wagons.append((float(x), float(y), float(math.atan2(y2 - y, x2 - x)), int(k == 2 and not s.wagons)))
                    a += 16.0
                a += float(s.rng.uniform(40, 150))
        # appontement le long de la berge, puis épis sur pieux, puis les deux cales du chantier naval
        for a in np.arange(s.s0 + 20, s.s0 + 1230, 90):
            s.quais.append((s.bord(a, -38)[0], s.bord(min(a + 90, s.s0 + 1230), -38)[0]))
        for a in np.arange(s.s0 + 90, s.s0 + 1200, 185):
            s.quais.append((s.bord(a, -30)[0], s.bord(a, -92)[0]))
        for a in (s.s0 + 1300, s.s0 + 1370):
            s.quais.append((s.bord(a, 34)[0], s.bord(a, -60)[0]))

    def _rues(s):
        """Trame des faubourgs : les tronçons de rue dont le poids de zone dépasse 0,35."""
        for axe, pas, n, long_ in ((0, ILOT_V, 26, 3200.0), (1, ILOT_U, 34, 1400.0)):
            for k in range(-2, n):
                t = np.arange(-250.0, long_, 13.0)
                pts = np.array([s.trame(a, k * pas) if axe == 0 else s.trame(k * pas, a - 200) for a in t])
                w = s.poids(pts, 17)
                ok = (w > 0.35) & (s.poids(pts, 16) < 0.5) & np.array([s.sec(p) for p in pts])
                nord = pts[:, 1] > NORD
                ok &= ~nord | (k % 2 == 0)
                morceau, ou = [], False
                for p, o, n_ in zip(pts, ok, nord):
                    if o and (not morceau or n_ == ou):
                        morceau.append(p)
                        ou = n_
                        continue
                    if o:
                        morceau.append(p)                            # le point de jonction sert aux deux
                    if len(morceau) > 3:
                        (s.chemins if ou else s.rues).append(np.array(morceau))
                    morceau, ou = ([p], n_) if o else ([], False)
                if len(morceau) > 3:
                    (s.chemins if ou else s.rues).append(np.array(morceau))

    # ------------------------------------------------------------- couleurs
    def peindre(s, col):
        c = s.c
        X, Y, PAS = c.X, c.Y, c.PAS
        j0, j1 = int((1100 - c.X0) / PAS), int((5700 - c.X0) / PAS)
        i0, i1 = int((-4500 - c.Y0) / PAS), int((-2100 - c.Y0) / PAS)
        f = np.s_[i0:i1, j0:j1]
        x, y = X[f], Y[f]
        sec = np.isnan(c.eau[f])
        pts = np.column_stack([x.ravel(), y.ravel()])
        sous = col[f].copy()

        def poser(w, teinte):
            nonlocal sous
            w = np.clip(w, 0, 1) * sec
            sous += (teinte - sous) * w[..., None].astype(np.float32)

        def bruit(ech, graine, a=-0.25, b=0.25):
            return lisse(a, b, fbm(x, y, ech, 3, 0.6, graine))

        def mel(a, b, t):
            return a + (b - a) * t[..., None].astype(np.float32)

        g1, g2, g3 = bruit(170, 401), bruit(60, 402), bruit(26, 403)

        # ---- faubourgs
        w17 = s.poids(pts, 17).reshape(x.shape)
        u, v = s.vers_trame(x, y)
        iu, iv = np.floor(u / ILOT_U).astype(np.int64), np.floor(v / (ILOT_V / 2)).astype(np.int64)
        lot = np.floor((u % ILOT_U) / LOT).astype(np.int64)
        # jardins de plus en plus grands vers le nord et le bayou
        nord = lisse(-3150, -2750, y + fbm(x, y, 260, 3, 0.6, 404) * 130)
        grand = nord > 0.55
        cle = np.where(grand, (np.floor(u / 34).astype(np.int64) * 733 + np.floor(v / 46).astype(np.int64) * 911),
                       iu * 7919 + iv * 104729 + lot * 613)
        h = (np.abs(cle * 2654435761 % 1000003) % 100) / 100.0
        herbe = mel(C(112, 140, 66), C(140, 150, 78), g2)
        cour = mel(C(168, 140, 102), C(146, 122, 88), g3)
        rangs = (np.floor(np.where(h * 97 % 1 < 0.5, u, v) / 7.0) % 2).astype(np.float32)
        potager = mel(C(112, 84, 56), C(92, 124, 52), rangs * 0.85)
        sol17 = np.where((h < 0.38)[..., None], herbe, cour)
        sol17 = np.where((h > 0.82 - 0.5 * nord)[..., None], potager, sol17)
        sol17 = np.where((grand & (h < 0.2))[..., None], mel(C(124, 148, 70), C(150, 140, 76), g1), sol17)
        # près de la ville : brique serrée
        dv = np.full(x.shape, 1e9)
        pres = np.asarray(c.ville_poly, float)
        for a, b in zip(pres, np.roll(pres, -1, axis=0)):
            ab = b - a
            t = np.clip(((x - a[0]) * ab[0] + (y - a[1]) * ab[1]) / max(float(ab @ ab), 1e-9), 0, 1)
            dv = np.minimum(dv, np.hypot(x - a[0] - t * ab[0], y - a[1] - t * ab[1]))
        brique = mel(C(154, 126, 108), C(172, 150, 128), g3)
        sol17 = mel(sol17, brique, lisse(280, 90, dv + (g1 - 0.5) * 120) * (~grand))
        poser(np.clip(w17 * 1.25, 0, 1), sol17)

        # ---- zone industrielle
        w16 = s.poids(pts, 16).reshape(x.shape)
        dist, absc = c.champ_ligne(s.B, 800)
        d, a = np.where(np.isfinite(dist[f]), dist[f], 9000), absc[f]
        d = d + (fbm(x, y, 90, 3, 0.6, 405) * 14).astype(np.float32)
        # transition vers la ville : la berge est déjà pavée avant le contour
        avant = lisse(s.s0 - 420, s.s0 - 150, a) * lisse(170, 110, d) * (a < s.s0 + 60)
        friche = mel(C(132, 134, 78), C(166, 148, 92), g1)
        friche = mel(friche, C(128, 104, 80), g2 * bruit(120, 406, 0.0, 0.3))
        terre = mel(C(120, 100, 84), C(94, 82, 72), g1)
        noir = mel(C(78, 70, 64), C(100, 90, 80), g2)
        pave = mel(C(132, 112, 100), C(150, 128, 108), g3)
        sol16 = mel(terre, friche, np.maximum(lisse(350, 520, d), bruit(150, 407, 0.05, 0.3)) * lisse(120, 230, d))
        sol16 = mel(sol16, noir, lisse(215, 185, d) * lisse(80, 105, d))
        sol16 = mel(sol16, pave, lisse(105, 85, d))
        # vers l'est : terrains vagues puis prés
        sol16 = mel(sol16, friche, lisse(4380, 4700, x + (g1 - 0.5) * 220) * lisse(30, 80, d))
        est = lisse(4850, 5300, x + (g1 - 0.5) * 300) * lisse(30, 90, d)
        poser(np.clip(avant, 0, 1) * (1 - w16), pave)
        poser(np.clip(w16 * 1.3, 0, 1) * (1 - est), sol16)
        vague = lisse(4750, 4950, x) * lisse(5450, 5050, x) * lisse(650, 300, d) * (y < -2900)
        poser(vague * (1 - w16) * (0.35 + 0.4 * g2), friche)
        # planches de l'appontement
        poser(((d < 8) & (a > s.s0 - 40) & (a < s.s0 + 1250)).astype(np.float32) * (w16 > 0.2), C(128, 106, 82))
        col[f] = sous

        def lignes(ls, demi, teinte):
            for l in ls:
                dd, _ = c.champ_ligne(np.asarray(l, float), demi + 8)
                w = lisse(demi + 3, demi - 1.5, dd[f]) * sec
                col[f] += (teinte - col[f]) * w[..., None].astype(np.float32)

        lignes(s.rues, 3.8, C(184, 162, 128))
        lignes(s.chemins, 2.6, C(162, 132, 94))
        lignes(s.gare, 4.5, C(108, 94, 84))
        return col

    def milieux(s, milieu, noms):
        """Marque les deux milieux nouveaux, sur la terre ferme et hors du Vieux Carré."""
        c = s.c
        boite = (c.X > 1100) & (c.X < 5700) & (c.Y > -4500) & (c.Y < -2100) & np.isnan(c.eau) & (milieu != noms.index("ville"))
        pts = np.column_stack([c.X[boite], c.Y[boite]])
        m = milieu[boite]
        m[s.poids(pts, 17) > 0.5] = noms.index("faubourgs")
        m[s.poids(pts, 16) > 0.5] = noms.index("industrie")
        milieu[boite] = m

    # ------------------------------------------------------------- bâtiments et végétation
    def implanter(s, veg, bati):
        """Renvoie (veg, bati) : l'existant nettoyé dans les deux zones, plus le nouveau bâti et les nouveaux arbres."""
        T, rng = s.T, s.rng
        anciens = np.array(bati, float)
        # hors zone 16 et hors des anciens « shotguns du faubourg aval », empilés au bout de la berge
        pile = (anciens[:, 0] == T["shotgun"]) & (anciens[:, 1] > 3100) & (anciens[:, 1] < 3250) & (anciens[:, 2] < -4000)
        garde = ~pile & (s.poids(anciens[:, 1:3], 16) < 0.5)
        anciens = anciens[garde]
        arbre_b = cKDTree(anciens[:, 1:3])
        neuf = []
        pris = []                                                    # (x, y, rayon)

        def libre(p, r, dr=16.0, df=22.0, voies=True):
            if not s.sec(p) or arbre_b.query(p)[0] < r + 8:
                return False
            if s.routes.query(p)[0] < dr or (voies and s.rail.query(p)[0] < df):
                return False
            return all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > (r + rq) ** 2 for q in pris_pres(p) for rq in (q[2],))

        cases = {}

        def pris_pres(p):
            i, j = int(p[0] // 100), int(p[1] // 100)
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    yield from cases.get((i + di, j + dj), ())

        def poser(genre, p, ang, lx, ly, ht, r=None):
            neuf.append((T[genre], p[0], p[1], s.sol(p), ang, lx, ly, ht))
            r = max(lx, ly) * 0.45 if r is None else r
            cases.setdefault((int(p[0] // 100), int(p[1] // 100)), []).append((p[0], p[1], r))

        def au_bord(genre, a, d, lx, ly, ht, travers=False, essai=True, **kw):
            p, ang = s.bord(a, d)
            if essai and not libre(p, min(lx, ly) * 0.5, **kw):
                return None
            if not s.sec(p):
                return None
            poser(genre, p, ang + (math.pi / 2 if travers else 0), lx, ly, ht)
            return p

        # ---- zone industrielle : quais et grues, hangars, magasins, voies, usines
        s0 = s.s0
        cheminees = []
        for a in (s0 + 130, s0 + 330, s0 + 520, s0 + 700, s0 + 900, s0 + 1090):
            au_bord("grue", a + rng.uniform(-30, 30), -14, 9, 9, rng.uniform(22, 27), travers=True, essai=False)
        for a in np.arange(s0 + 60, s0 + 1200, 92):
            au_bord("hangar", a, 30, rng.uniform(66, 80), rng.uniform(20, 25), rng.uniform(8, 10), voies=False, dr=8)
        for a in np.arange(s0 + 40, s0 + 1180, 60):
            au_bord("entrepot" if rng.random() < 0.75 else "brique", a + rng.uniform(-6, 6), 74, rng.uniform(40, 52),
                    rng.uniform(24, 30), rng.uniform(11, 16), dr=10, df=20)
        # raffinerie de sucre
        au_bord("usine", s0 + 560, 262, 84, 40, 32, essai=False)
        au_bord("usine", s0 + 640, 262, 46, 34, 18, essai=False)
        au_bord("usine", s0 + 470, 252, 40, 28, 15, essai=False)
        for a, d in ((s0 + 530, 308), (s0 + 610, 308)):
            cheminees.append(au_bord("cheminee", a, d, 8, 8, 46, essai=False))
        au_bord("chateau_eau", s0 + 410, 232, 14, 14, 25, essai=False)
        au_bord("chateau_eau", s0 + 945, 240, 13, 13, 23, essai=False)
        for a, d in ((s0 + 190, 300), (s0 + 830, 280), (s0 + 1040, 320), (s0 + 300, 420), (s0 + 760, 430), (s0 + 1180, 250)):
            p = au_bord("usine", a, d, rng.uniform(46, 62), rng.uniform(26, 32), rng.uniform(12, 17), df=26)
            if p is not None:
                cheminees.append(au_bord("cheminee", a + 40, d + 18, 6, 6, rng.uniform(28, 38), essai=False))
        # ateliers, remises et quelques maisons d'ouvriers, de plus en plus clairsemés
        for d in np.arange(215, 660, 44):
            for a in np.arange(s0 + 20, s0 + 1420, 44):
                p, ang = s.bord(a + rng.uniform(-10, 10), d + rng.uniform(-8, 8))
                w = float(s.poids(p, 16)[0])
                occ = w * lisse(720, 260, d) * lisse(4720, 4300, p[0]) * 0.72
                tirage, forme = rng.random(), rng.random()
                if tirage > occ:
                    continue
                if not libre(p, 11):
                    continue
                if d > 430 and forme < 0.55:
                    poser("shotgun", p, ang + math.pi / 2, 18, 8.5, 6)
                elif forme < 0.8:
                    poser("grange", p, ang, rng.uniform(18, 30), rng.uniform(12, 17), rng.uniform(6, 8))
                else:
                    poser("entrepot", p, ang, rng.uniform(28, 40), rng.uniform(16, 22), rng.uniform(8, 11))
        # chantier naval : deux coques sur cale, scierie
        for a in (s0 + 1300, s0 + 1370):
            au_bord("coque", a, 2, 44, 13, 11, travers=True, essai=False)
        au_bord("hangar", s0 + 1335, 62, 70, 24, 10, essai=False)
        au_bord("grue", s0 + 1335, 8, 9, 9, 24, travers=True, essai=False)
        # transition vers la ville : entrepôts puis échoppes
        for a in np.arange(s0 - 320, s0 - 20, 56):
            au_bord("entrepot", a, 34, rng.uniform(38, 48), rng.uniform(20, 24), rng.uniform(9, 13), dr=10)
            au_bord("brique" if a < s0 - 170 else "entrepot", a + 18, 74, rng.uniform(24, 34), rng.uniform(16, 20),
                    rng.uniform(9, 13), dr=10)

        # ---- faubourgs : équipements, puis maisons au bord des rues
        def pres_de(x, y, genre, lx, ly, ht, garde_=0.0):
            """Place un équipement sur l'îlot libre le plus proche de (x, y)."""
            u0, v0 = s.vers_trame(x, y)
            i0, j0 = int(u0 // ILOT_U), int(v0 // ILOT_V)
            for di, dj in sorted(((a, b) for a in range(-3, 4) for b in range(-3, 4)), key=lambda q: q[0] ** 2 + q[1] ** 2):
                p = s.trame((i0 + di + 0.5) * ILOT_U, (j0 + dj + 0.5) * ILOT_V)
                if libre(p, max(lx, ly) * 0.5) and float(s.poids(p, 17)[0]) > 0.6:
                    poser(genre, p, TH, lx, ly, ht, r=max(lx, ly) * 0.55 + garde_)
                    return p
            return None

        s.ecole = pres_de(2720, -3060, "ecole", 36, 18, 13, 14)
        if s.ecole is not None:                                      # terrain de jeu à côté : on le laisse vide
            for dx in (-60.0, 60.0):
                q = s.ecole + (dx, 0)
                cases.setdefault((int(q[0] // 100), int(q[1] // 100)), []).append((q[0], q[1], 24.0))
        for x, y in ((2350, -3150), (3050, -2900), (3550, -2830), (4100, -2800)):
            pres_de(x, y, "eglise_bois", 24, 12, 19, 6)

        compte = 0
        for i in range(-2, 32):
            for j in range(-2, 22):
                for cote, v in ((-1, j * ILOT_V + 15), (1, (j + 1) * ILOT_V - 15)):
                    for k in range(int((ILOT_U - 14) // LOT)):
                        u = i * ILOT_U + 13 + k * LOT
                        p = s.trame(u, v)
                        if not (1200 < p[0] < 5100 and -3900 < p[1] < -2200):
                            continue
                        w = float(s.poids(p, 17)[0])
                        if w < 0.2 or float(s.poids(p, 16)[0]) > 0.5:
                            continue
                        dv = s.a_la_ville(p)
                        serre = dv < 230
                        occ = 0.93 if serre else (0.6 if dv < 800 else 0.34)
                        occ *= 1 - 0.8 * float(lisse(-3000, -2650, p[1]))
                        tirage, forme, gris = rng.random(), rng.random(), rng.uniform(-1, 1, 2)
                        if p[1] > NORD and (j if cote < 0 else j + 1) % 2:
                            continue                                 # pas de maison sans chemin devant
                        if tirage > occ * w:
                            continue
                        coin = k in (0, int((ILOT_U - 14) // LOT) - 1)
                        epicerie = coin and compte % 62 == 30
                        double = not serre and forme < 0.17
                        lx = 20.0 if serre else 18.5
                        ly = 12.5 if double else (11.5 if serre and forme < 0.55 else 8.6)
                        if not libre(p, ly * 0.45, dr=15, df=23):
                            continue
                        p = p + gris * 0.8
                        ang = TH + math.pi / 2
                        if epicerie:
                            poser("commerce", p, TH, 14, 12, 9, r=5.5)
                        elif serre and forme < 0.55:
                            poser("brique", p, ang, lx, ly, float(rng.uniform(9, 11)), r=ly * 0.45)
                        else:
                            poser("shotgun", p, ang, lx, ly, float(rng.uniform(5.6, 7.0)), r=ly * 0.45)
                        compte += 1
        # quelques cabanes de maraîchers entre les faubourgs et le bayou
        for _ in range(260):
            p = np.array((rng.uniform(1900, 4500), rng.uniform(-2780, -2350)))
            w = float(s.poids(p, 17)[0])
            if rng.random() < 0.3 and w < 0.95 and libre(p, 14):
                poser("cabane", p, TH + float(rng.uniform(-0.3, 0.3)), 15, 10, 6)

        bati = np.concatenate([anciens, np.array(neuf, float)])
        s.cheminees = [(float(p[0]), float(p[1]), 40.0) for p in cheminees if p is not None]
        return s._vegetation(veg, bati, np.array(neuf, float)), [tuple(r) for r in bati]

    def sol(s, p):
        i, j = int(round((p[1] - s.c.Y0) / s.c.PAS)), int(round((p[0] - s.c.X0) / s.c.PAS))
        return float(s.c.h[min(max(i, 0), s.c.h.shape[0] - 1), min(max(j, 0), s.c.h.shape[1] - 1)])

    def _vegetation(s, veg, bati, neuf):
        E, rng = s.E, s.rng
        p = veg[:, 1:3].astype(float)
        boite = (p[:, 0] > 1100) & (p[:, 0] < 5700) & (p[:, 1] > -4500) & (p[:, 1] < -2100)
        w = np.zeros(len(veg))
        w[boite] = np.maximum(s.poids(p[boite], 16), s.poids(p[boite], 17))
        # la forêt de campagne s'efface ; les chênes de l'Esplanade restent
        esplanade = (veg[:, 0] == E["chene_vert"]) & boite
        if esplanade.any():
            esplanade[esplanade] = s.routes.query(p[esplanade])[0] < 40
        retire = boite & ~esplanade & (rng.random(len(veg)) < np.clip(w * 1.2, 0, 1))
        # rien sous les nouveaux bâtiments ni sur les voies de triage
        nb = cKDTree(neuf[:, 1:3])
        d, i = nb.query(p[boite])
        sous = np.zeros(len(veg), bool)
        sous[boite] = d < np.maximum(neuf[i, 5], neuf[i, 6]) * 0.6
        sur_voie = np.zeros(len(veg), bool)
        sur_voie[boite] = cKDTree(np.concatenate([dense(l) for l in s.gare])).query(p[boite])[0] < 12
        veg = veg[~(retire | sous | sur_voie)]

        ajout = []
        tous = cKDTree(bati[:, 1:3])
        voies = cKDTree(np.concatenate([dense(l) for l in s.gare] + [s.rail.data]))

        def planter(espece, pts, ech, garde=8.0):
            pts = np.asarray(pts, float).reshape(-1, 2)
            if not len(pts):
                return
            d, i = tous.query(pts)
            ok = (d > np.minimum(bati[i, 5], bati[i, 6]) * 0.5 + garde * 0.5) & (s.routes.query(pts)[0] > 12)
            ok &= (voies.query(pts)[0] > 14) & np.array([s.sec(q) for q in pts])
            for q in pts[ok]:
                ajout.append((E[espece], q[0], q[1], s.sol(q), rng.uniform(*ech), rng.uniform(0, 6.283)))

        def semis(n, num, boite_, seuil=0.3):
            pts = np.column_stack([rng.uniform(boite_[0], boite_[1], n), rng.uniform(boite_[2], boite_[3], n)])
            w = s.poids(pts, num)
            return pts[(w > seuil) & (rng.random(n) < w)]

        b17 = (1500, 4900, -3900, -2350)
        planter("chene", semis(1700, 17, b17), (0.42, 0.68))          # pacaniers
        planter("chene_vert", semis(650, 17, b17), (0.35, 0.6))
        planter("bananier", semis(2300, 17, b17), (0.4, 0.68), garde=3)
        planter("magnolia", semis(260, 17, b17), (0.4, 0.6))
        b16 = (3300, 5300, -3900, -2900)
        brous = semis(2600, 16, b16)
        brous = brous[(brous[:, 0] > 4350) | (rng.random(len(brous)) < 0.14)]
        planter("sauge", brous, (0.55, 1.0), garde=3)
        planter("chene", semis(240, 16, b16)[:, :], (0.3, 0.55))
        planter("saule", [s.bord(a, rng.uniform(-30, -8))[0] for a in np.arange(s.s0 + 1420, s.Bs[-1] - 10, 17)], (0.55, 0.95))
        planter("saule", [s.bord(a, rng.uniform(-30, -10))[0] for a in np.arange(s.s0 - 40, s.s0 + 1250, 120)], (0.45, 0.7))
        planter("roseau", [s.bord(rng.uniform(s.s0 + 1430, s.Bs[-1] - 10), rng.uniform(-40, -15))[0] for _ in range(70)],
                (0.6, 1.1), garde=2)
        return np.concatenate([veg, np.array(ajout, np.float32)]).astype(np.float32)
