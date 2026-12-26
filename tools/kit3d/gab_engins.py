"""Gabarits des engins civils : grands bateaux (bac, vapeur à roue, maison flottante, coque sur cale, épave), wagons,
tramway, boghei. Bâtis l'avant vers -y (exportés l'avant vers +x), sauf le wagon, bâti directement le long de x."""
import math

from gabarits import BOIS, Gabarit, T, choix, entier, nombre, oui, pan_de_toit, place, roue_bois, texte
from gab_batiments import V, mur, plan

PI = math.pi


# ------------------------------------------------------------------ coques
def bande(m, pts_a, pts_b, e, dx, dz, mat, **kw):
    """Bordé : solide entre deux lignes de points, épaisseur e dans la direction (dx, 0, dz)."""
    P, F = [], []
    for a, b in zip(pts_a, pts_b):
        P += [a, b, (b[0] + dx * e, b[1], b[2] + dz * e), (a[0] + dx * e, a[1], a[2] + dz * e)]
    for i in range(len(pts_a) - 1):
        for k in range(4):
            p, q = i * 4 + k, i * 4 + (k + 1) % 4
            F.append([p, q, q + 4, p + 4])
    F += [[0, 3, 2, 1], [len(P) - 4, len(P) - 3, len(P) - 2, len(P) - 1]]
    kw.setdefault("var", 0.26)
    m.piece(P, F, mat, fil=(0, 1, 0), biseau=0.0, **kw)


def forme(L, W, C, style):
    """section(t) -> (demi-largeur au fond, demi-largeur au plat-bord, fond, plat-bord) ; t = 0 à la proue (-y)."""
    def chaland(t):
        a = max(0.0, (0.16 - t) / 0.16) + max(0.0, (t - 0.84) / 0.16)
        g = W / 2 * (1 - 0.14 * a ** 2)
        return g * 0.93, g, C * 0.65 * a ** 1.6, C + C * 0.08 * a

    def navire(t):
        g = W / 2 * (math.sin(PI / 2 * min(1, t / 0.42)) ** 0.75 if t < 0.42 else 1 - 0.3 * ((t - 0.42) / 0.58) ** 2)
        g = max(0.09, g)
        return g * 0.55 if t < 0.95 else g * 0.45, g, C * 0.45 * max(0, (0.25 - t) / 0.25) ** 2 + C * 0.25 * max(0, (t - 0.75) / 0.25) ** 2, C + C * 0.28 * max(0, (0.35 - t) / 0.35) ** 2 + C * 0.12 * max(0, (t - 0.8) / 0.2) ** 2
    return chaland if style == "chaland" else navire


def y_de(L, t):
    return -L / 2 + L * t


def profil_flanc(sec, t, u, sx, saillie=0.0):
    f, g, z0, z1 = sec(t)
    return (sx * (f + (g - f) * u ** 0.55 + saillie), z0 + (z1 - z0) * u)


def bordages(m, sec, L, ns, nb, mat, ep=0.06, jusqu=None, depuis_t=0.0, a_t=1.0, trous=0.0):
    """Flancs à clins (nb virures) ; jusqu(t, sx) : part de la hauteur bordée (coque en chantier ou épave)."""
    ts = [depuis_t + (a_t - depuis_t) * i / ns for i in range(ns + 1)]
    for sx in (-1, 1):
        for k in range(nb):
            morceau_a, morceau_b = [], []

            def pose():
                if len(morceau_a) > 1:
                    bande(m, list(morceau_a), list(morceau_b), ep, -sx, 0, mat)
                morceau_a.clear(), morceau_b.clear()
            for t in ts:
                h = 1.0 if jusqu is None else jusqu(t, sx)
                if k / nb >= h - 0.01 or (trous and m.r.random() < trous):
                    pose()
                    continue
                for u, out in ((k / nb, morceau_a), (min(h, (k + 1.04) / nb), morceau_b)):
                    x, z = profil_flanc(sec, t, u, sx, 0.012 * (nb - k))
                    out.append((x, y_de(L, t), z))
            pose()


def fond(m, sec, L, ns, mat, n=4):
    for k in range(n):
        a, b = [], []
        for i in range(ns + 1):
            f, g, z0, z1 = sec(i / ns)
            a.append((-f + 2 * f * k / n + 0.005, y_de(L, i / ns), z0))
            b.append((-f + 2 * f * (k + 1) / n - 0.005, y_de(L, i / ns), z0))
        bande(m, a, b, 0.06, 0, 1, mat)


def pont_bateau(m, sec, L, ns, mat, pas=0.22, retrait=0.06, dz=0.0, t0=0.0, t1=1.0):
    """Pont de planches en long, qui suit la forme de la coque."""
    wmax = max(sec(i / 40)[1] for i in range(41))
    n = max(2, int(2 * wmax / pas))
    for k in range(n):
        x0, x1 = -wmax + k * 2 * wmax / n + 0.006, -wmax + (k + 1) * 2 * wmax / n - 0.006
        a, b = [], []
        for i in range(ns + 1):
            t = t0 + (t1 - t0) * i / ns
            f, g, z0, z1 = sec(t)
            g -= retrait
            u0, u1 = max(x0, -g), min(x1, g)
            if u1 - u0 > 0.02:
                a.append((u0, y_de(L, t), z1 + dz - 0.05))
                b.append((u1, y_de(L, t), z1 + dz - 0.05))
            elif len(a) > 1:
                break
        if len(a) > 1:
            bande(m, a, b, 0.05, 0, 1, mat, var=0.2)


def extremites(m, sec, L, mat):
    for t in (0.0, 1.0):
        f, g, z0, z1 = sec(t)
        y = y_de(L, t)
        m.prisme([(-f - 0.03, z0), (f + 0.03, z0), (g + 0.03, z1), (-g - 0.03, z1)], y - 0.05, y + 0.05, "xz", mat, fil=(1, 0, 0), var=0.2)


def lisse_plat_bord(m, sec, L, ns, mat="cypres_sombre", h=0.12, t0=0.0, t1=1.0):
    for sx in (-1, 1):
        a, b = [], []
        for i in range(ns + 1):
            t = t0 + (t1 - t0) * i / ns
            f, g, z0, z1 = sec(t)
            a.append((sx * (g - 0.08), y_de(L, t), z1 - 0.02))
            b.append((sx * (g + 0.08), y_de(L, t), z1 - 0.02))
        bande(m, a, b, h, 0, 1, mat)


def rambarde(m, sec, L, t0, t1, z=None, h=1.0, pas=1.6, mat="peint_blanc", cotes=(-1, 1)):
    n = max(1, int((t1 - t0) * L / pas))
    for sx in cotes:
        pts = []
        for i in range(n + 1):
            t = t0 + (t1 - t0) * i / n
            f, g, z0, z1 = sec(t)
            x, zz = sx * (g - 0.14), (z1 if z is None else z)
            m.boite(x - 0.045, x + 0.045, y_de(L, t) - 0.045, y_de(L, t) + 0.045, zz, zz + h, mat)
            pts.append((x, y_de(L, t), zz))
        for hh in (h * 0.55, h):
            m.tube([(x, y, zz + hh) for x, y, zz in pts], 0.04, mat, 6)
        for (x0, y0, z0), (x1, y1, _) in zip(pts, pts[1:]):
            m.collision_points([(x0 - 0.05, y0, z0), (x0 + 0.05, y0, z0), (x1 - 0.05, y1, z0), (x1 + 0.05, y1, z0), (x0, y0, z0 + h), (x1, y1, z0 + h)])


def collision_coque(m, sec, L, n=6, zmax=None):
    for i in range(n):
        pts = []
        for t in (i / n, (i + 1) / n):
            f, g, z0, z1 = sec(t)
            z = z1 if zmax is None else zmax(t)
            pts += [(-f, y_de(L, t), z0), (f, y_de(L, t), z0), (-g, y_de(L, t), z), (g, y_de(L, t), z)]
        m.collision_points(pts)


def cordage_love(m, x, y, z, r=0.3):
    m.tube([(x + (r - 0.1 * k / 100) * math.cos(k * 0.33), y + (r - 0.1 * k / 100) * math.sin(k * 0.33), z + 0.03 + 0.0005 * k) for k in range(100)], 0.028, "corde", 6)


def tonneau_(m, x, y, z, r=0.3, h=0.85, mat="cypres_sombre"):
    m.tour([(0, 0), (r * 0.82, 0), (r, h * 0.35), (r, h * 0.65), (r * 0.82, h), (0, h)], 14, mat, centre=(x, y, z), var=0.2)
    for f in (0.08, 0.3, 0.7, 0.92):
        rr = r * (0.85 + 0.16 * math.sin(PI * f))
        m.tour([(rr, 0), (rr + 0.012, 0), (rr + 0.012, 0.04), (rr, 0.04)], 14, "fer_rouille", centre=(x, y, z + h * f - 0.02), lisse=True)
    m.collision(x - r, x + r, y - r, y + r, z, z + h)


def caisse_(m, x, y, z, c=0.6, angle=0.0, mat="pin"):
    d, nc = m.depuis(), len(m.colliders)
    m.boite(-c / 2, c / 2, -c / 2, c / 2, 0.0, c, mat, var=0.25)
    for s in (-1, 1):
        for zz in (0.04, c - 0.1):
            m.boite(-c / 2 - 0.012, c / 2 + 0.012, s * c / 2 - 0.012, s * c / 2 + 0.012, zz, zz + 0.07, "cypres")
            m.boite(s * c / 2 - 0.012, s * c / 2 + 0.012, -c / 2 + 0.014, c / 2 - 0.014, zz + 0.001, zz + 0.069, "cypres")
    m.collision(-c / 2, c / 2, -c / 2, c / 2, 0, c)
    place(m, d, nc, T(x, y, z, rz=angle))


def roue_aubes_bateau(m, y, zc, r, large, mat="peint_rouge"):
    """Roue arrière à aubes, axe transversal."""
    for x in (-large / 2 + 0.12, 0.0, large / 2 - 0.12):
        m.tour([(r - 0.36, -0.05), (r - 0.24, -0.05), (r - 0.24, 0.05), (r - 0.36, 0.05)], 36, mat, centre=(x, y, zc), axe="x", lisse=True)
        for k in range(12):
            a = 2 * PI * k / 12
            m.tube([(x, y + 0.14 * math.cos(a), zc + 0.14 * math.sin(a)), (x, y + (r - 0.28) * math.cos(a), zc + (r - 0.28) * math.sin(a))], 0.05, mat, 6)
    for k in range(20):
        a = 2 * PI * k / 20
        u, v = math.cos(a), math.sin(a)
        m.planche((-large / 2, y + (r - 0.14) * u, zc + (r - 0.14) * v), (large / 2, y + (r - 0.14) * u, zc + (r - 0.14) * v), 0.3, 0.04, mat, dehors=(0, -v, u), segments=2, var=0.3)
    m.tube([(-large / 2 - 0.25, y, zc), (large / 2 + 0.25, y, zc)], 0.12, "fer", 12)
    m.collision(-large / 2, large / 2, y - r, y + r, max(0, zc - r), zc + r)


# ------------------------------------------------------------------ bateaux
def bateau_dims(v):
    L, W, g = v["longueur"], v["largeur"], v["genre"]
    if g == "bac":
        return (W + 0.4, L + 1.1, None)
    if g == "epave":
        return (W * 1.55, L + 1.2, None)
    if g == "coque":
        return (W + 1.9, L + 0.8, None)
    return (W + 0.5, L + 0.9, None)


def bateau(m, v):
    g, L, W = v["genre"], v["longueur"], v["largeur"]
    peint, bois = v["peinture"], v["bois"]
    ns = max(14, int(L * 1.6))
    if g == "bac":
        C = 0.85
        Lc = L - 2.6
        sec = forme(Lc, W, C, "chaland")
        bordages(m, sec, Lc, ns, 4, "cypres_sombre")
        fond(m, sec, Lc, ns, "goudron", 6)
        extremites(m, sec, Lc, "cypres_sombre")
        pont_bateau(m, sec, Lc, ns, bois, 0.26)
        lisse_plat_bord(m, sec, Lc, ns)
        for sy in (-1, 1):                                            # tabliers d'embarquement relevés et chaînes
            d, nc = m.depuis(), len(m.colliders)
            n = max(4, int((W - 1.0) / 0.24))
            for i in range(n):
                x = -(W - 1.0) / 2 + (i + 0.5) * (W - 1.0) / n
                m.planche((x, 0, 0), (x, 1.5, 0), (W - 1.0) / n - 0.012, 0.07, bois, dehors=(0, 0, 1), var=0.25, segments=2)
            for y in (0.25, 1.25):
                m.boite(-(W - 1.0) / 2, (W - 1.0) / 2, y - 0.07, y + 0.07, -0.11, -0.036, "fer_rouille")
            m.collision(-(W - 1.0) / 2, (W - 1.0) / 2, 0, 1.5, -0.05, 0.05)
            place(m, d, nc, T(0, sy * (Lc / 2 - 0.05), C + 0.1, rz=0 if sy > 0 else PI, rx=0.16))
            for sx in (-1, 1):
                x = sx * (W - 1.2) / 2
                m.boite(x - 0.11, x + 0.11, sy * (Lc / 2 - 0.45) - 0.11, sy * (Lc / 2 - 0.45) + 0.11, C - 0.05, C + 1.25, "cypres_sombre")
                m.tube([(x, sy * (Lc / 2 - 0.45), C + 1.15), (x, sy * (Lc / 2 + 1.33), C + 0.36)], 0.022, "fer_rouille", 6)
        rambarde(m, sec, Lc, 0.12, 0.88, h=1.0, pas=1.6, mat="cypres")
        # abri du passeur et treuil, d'un côté
        xa = -W / 2 + 0.95
        for sx in (-1, 1):
            for sy in (-1, 1):
                m.boite(xa + sx * 0.6 - 0.05, xa + sx * 0.6 + 0.05, sy * 0.9 - 0.05, sy * 0.9 + 0.05, C - 0.02, C + 2.1, "cypres_sombre")
        for i in range(9):
            y = -0.9 + (i + 0.5) * 0.2
            m.planche((xa - 0.64, y, C), (xa - 0.64, y, C + 2.0), 0.19, 0.03, peint, dehors=(-1, 0, 0), segments=2)
        m.boite(xa - 0.85, xa + 0.85, -1.15, 1.15, C + 2.1, C + 2.16, "tole_rouillee")
        m.collision(xa - 0.66, xa + 0.66, -0.95, 0.95, C, C + 2.15)
        m.tube([(xa - 0.3, 0.0, C + 0.55), (xa + 0.35, 0.0, C + 0.55)], 0.24, "cypres", 14)
        for x in (xa - 0.33, xa + 0.38):
            m.boite(x - 0.04, x + 0.04, -0.2, 0.2, C, C + 0.72, "fer_rouille")
        m.tour([(0.26, -0.02), (0.34, -0.02), (0.34, 0.02), (0.26, 0.02)], 20, "fer", centre=(xa + 0.48, 0, C + 0.55), axe="x", lisse=True)
        for k in range(4):
            a = PI * k / 4
            m.tube([(xa + 0.48, -0.3 * math.cos(a), C + 0.55 - 0.3 * math.sin(a)), (xa + 0.48, 0.3 * math.cos(a), C + 0.55 + 0.3 * math.sin(a))], 0.022, "fer", 6)
        if v["traction"] == "cable":
            x = W / 2 - 0.45
            for sy in (-1, 1):
                y = sy * (Lc / 2 - 0.9)
                m.boite(x - 0.1, x + 0.1, y - 0.1, y + 0.1, C - 0.05, C + 1.35, "cypres_sombre")
                m.tour([(0.03, -0.045), (0.15, -0.055), (0.11, 0), (0.15, 0.055), (0.03, 0.045)], 20, "fer", centre=(x, y, C + 1.48), axe="x", lisse=True)
                m.boite(x - 0.085, x - 0.06, y - 0.04, y + 0.04, C + 1.3, C + 1.52, "fer_rouille")
                m.boite(x + 0.06, x + 0.085, y - 0.04, y + 0.04, C + 1.3, C + 1.52, "fer_rouille")
                m.collision(x - 0.12, x + 0.12, y - 0.12, y + 0.12, C, C + 1.6)
            m.tube([(x, -L / 2 - 0.5, C + 0.25), (x, -Lc / 2 + 0.9, C + 1.62), (x, 0, C + 1.55), (x, Lc / 2 - 0.9, C + 1.62), (x, L / 2 + 0.5, C + 0.25)], 0.024, "corde", 6)
        else:
            for x in (W / 2 - 0.55, W / 2 - 0.8):
                m.tube([(x, -Lc * 0.38, C + 0.06), (x + 0.05, Lc * 0.4, C + 0.06)], 0.045, "pin", 8)
            for y in (-Lc * 0.25, Lc * 0.25):
                m.boite(W / 2 - 0.95, W / 2 - 0.4, y - 0.05, y + 0.05, C - 0.01, C + 0.015, "cypres_sombre")
        cordage_love(m, xa + 0.1, Lc * 0.28, C)
        tonneau_(m, W / 2 - 0.8, -Lc * 0.3, C) if v["chargement"] else None
        for k, (x, y, c) in enumerate(((-0.4, Lc * 0.22, 0.7), (0.4, Lc * 0.24, 0.55), (-0.3, Lc * 0.22, 0.45))):
            if v["chargement"]:
                caisse_(m, x, y, C + (0.71 if k == 2 else 0.0), c, m.r.uniform(-.3, .3))
        collision_coque(m, sec, Lc, 4)
    elif g == "vapeur":
        C = 1.15
        rr = min(1.9, W * 0.3)
        Lc = L - rr * 2 - 0.2
        sec = forme(Lc, W, C, "navire")
        d, nc = m.depuis(), len(m.colliders)
        bordages(m, sec, Lc, ns, 5, peint)
        fond(m, sec, Lc, ns, "goudron", 4)
        extremites(m, sec, Lc, peint)
        pont_bateau(m, sec, Lc, ns, bois, 0.2)
        lisse_plat_bord(m, sec, Lc, ns, "peint_blanc")
        collision_coque(m, sec, Lc, 6)
        # rouf du pont principal
        w = W * 0.62
        ya, yb = -Lc * 0.14, Lc * 0.44
        z0 = C
        H1 = 2.45
        n = max(2, int((yb - ya) / 1.6))
        baies = [("fenetre", -(yb - ya) / 2 + (i + 0.5) * (yb - ya) / n, z0 + 0.95, 0.7, 1.05) for i in range(n)]
        o = dict(style="planches", fin=False, boiseries="peint_blanc", portes="peint_vert", collision=False)
        mur(m, yb - ya, z0, z0 + H1, "peint_blanc", baies, T(-w / 2, (ya + yb) / 2, 0, rz=-PI / 2), **o)
        mur(m, yb - ya, z0, z0 + H1, "peint_blanc", baies, T(w / 2, (ya + yb) / 2, 0, rz=PI / 2), **o)
        mur(m, w, z0, z0 + H1, "peint_blanc", [("double", 0.0, z0, 1.4, 2.05)], T(0, ya, 0), **o)
        mur(m, w, z0, z0 + H1, "peint_blanc", [], T(0, yb, 0, rz=PI), **o)
        m.collision(-w / 2, w / 2, ya, yb, z0, z0 + H1)
        zu = z0 + H1
        wu = W * 0.82
        y0u, y1u = ya - 1.6, yb + 0.25
        nb = max(4, int(wu / 0.2))
        for i in range(nb):
            x = -wu / 2 + (i + 0.5) * wu / nb
            m.planche((x, y0u, zu + 0.04), (x, y1u, zu + 0.04), wu / nb - 0.008, 0.07, "peint_gris", dehors=(0, 0, 1), var=0.1)
        for sx in (-1, 1):
            m.boite(sx * wu / 2 - 0.05, sx * wu / 2 + 0.05, y0u, y1u, zu - 0.08, zu + 0.075, "peint_blanc", fil=[0, 1, 0])
            k = max(2, int((y1u - y0u) / 1.7))
            for i in range(k + 1):
                y = y0u + 0.06 + i * (y1u - y0u - 0.12) / k
                m.boite(sx * (wu / 2 - 0.07) - 0.045, sx * (wu / 2 - 0.07) + 0.045, y - 0.045, y + 0.045, C - 0.05, zu, "peint_blanc")
                m.boite(sx * (wu / 2 - 0.04) - 0.035, sx * (wu / 2 - 0.04) + 0.035, y - 0.035, y + 0.035, zu + 0.075, zu + 1.05, "peint_blanc")
            m.boite(sx * (wu / 2 - 0.04) - 0.045, sx * (wu / 2 - 0.04) + 0.045, y0u, y1u, zu + 1.05, zu + 1.12, "cypres_sombre", fil=[0, 1, 0])
            for i in range(int((y1u - y0u) / 0.22)):
                y = y0u + 0.11 + i * 0.22
                m.boite(sx * (wu / 2 - 0.04) - 0.012, sx * (wu / 2 - 0.04) + 0.012, y - 0.02, y + 0.02, zu + 0.076, zu + 1.051, "peint_blanc", biseau=0.0)
            m.collision(sx * wu / 2 - 0.08, sx * wu / 2 + 0.02 if sx > 0 else sx * wu / 2 + 0.08, y0u, y1u, zu, zu + 1.1)
        m.collision(-wu / 2, wu / 2, y0u, y1u, zu - 0.05, zu + 0.08)
        # timonerie
        pw, pl, ph = W * 0.36, 2.2, 2.2
        yp = ya + 0.9
        vitres = [("fenetre", -pw / 4, zu + 0.95, pw / 2 - 0.18, 1.0), ("fenetre", pw / 4, zu + 0.95, pw / 2 - 0.18, 1.0)]
        o2 = dict(o, collision=False)
        mur(m, pw, zu + 0.08, zu + ph, "peint_blanc", vitres, T(0, yp - pl / 2, 0), **o2)
        mur(m, pw, zu + 0.08, zu + ph, "peint_blanc", [("porte", 0.0, zu + 0.08, 0.75, 1.85)], T(0, yp + pl / 2, 0, rz=PI), **o2)
        cote = [("fenetre", 0.0, zu + 0.95, pl * 0.55, 1.0)]
        mur(m, pl, zu + 0.08, zu + ph, "peint_blanc", cote, T(-pw / 2, yp, 0, rz=-PI / 2), **o2)
        mur(m, pl, zu + 0.08, zu + ph, "peint_blanc", cote, T(pw / 2, yp, 0, rz=PI / 2), **o2)
        m.boite(-pw / 2 - 0.25, pw / 2 + 0.25, yp - pl / 2 - 0.3, yp + pl / 2 + 0.2, zu + ph, zu + ph + 0.12, "goudron", biseau=0.03)
        m.collision(-pw / 2, pw / 2, yp - pl / 2, yp + pl / 2, zu, zu + ph + 0.12)
        # cheminée(s)
        for k in range(v["cheminees"]):
            x = 0.0 if v["cheminees"] == 1 else (-1) ** k * w * 0.27
            yc = yp + pl / 2 + 1.1
            top = zu + 4.2
            m.tour([(0.27, 0), (0.3, 0), (0.3, top - zu), (0.27, top - zu)], 18, "fer", centre=(x, yc, zu + 0.05), lisse=True)
            m.tour([(0.29, 0), (0.42, 0.14), (0.42, 0.2), (0.29, 0.2)], 18, "fer", centre=(x, yc, top - 0.15), lisse=True)
            for z in (zu + 1.2, zu + 2.6):
                m.tour([(0.3, 0), (0.325, 0), (0.325, 0.08), (0.3, 0.08)], 18, "fer_rouille", centre=(x, yc, z), lisse=True)
            for sx in (-1, 1):
                m.tube([(x, yc, top - 0.6), (sx * wu / 2 * 0.9, yc + 1.6, zu + 0.1)], 0.01, "fer", 5)
            m.collision(x - 0.32, x + 0.32, yc - 0.32, yc + 0.32, zu, top)
        for sx in (-1, 1):                                            # manches à air et canot sur le toit
            xx = sx * wu * 0.26
            m.tube([(xx, yb - 1.0, zu + 0.08), (xx, yb - 1.0, zu + 0.8), (xx, yb - 1.25, zu + 1.0)], 0.12, "peint_blanc", 12)
        m.texte(v["nom"], (0, ya - 0.05, zu - 0.2), 0.24, "email_noir", w * 0.85) if v["nom"] else None
        m.tube([(0, -Lc / 2 + 0.8, C), (0, -Lc / 2 + 0.55, C + 4.2)], 0.06, "peint_blanc", 10)
        cordage_love(m, W * 0.18, -Lc * 0.3, C)
        if v["chargement"]:
            tonneau_(m, -W * 0.2, -Lc * 0.24, C)
            tonneau_(m, -W * 0.2 + 0.66, -Lc * 0.26, C)
            caisse_(m, W * 0.12, -Lc * 0.22, C, 0.75, 0.3)
            caisse_(m, -0.1, -Lc * 0.32, C, 0.6, -0.2)
        for sx in (-1, 1):                                            # bras de la roue
            f, gg, z0_, z1_ = sec(0.98)
            x = sx * (min(gg, W * 0.33) - 0.05)
            m.boite(x - 0.09, x + 0.09, Lc / 2 - 1.2, Lc / 2 + rr + 0.15, C - 0.02, C + 0.2, "cypres_sombre", fil=[0, 1, 0])
        roue_aubes_bateau(m, Lc / 2 + rr * 0.98, rr, rr, min(W * 0.62, W - 1.4))
        place(m, d, nc, T(0, -(rr * 2 - 0.0) / 2, 0))
    elif g == "flottante":
        C = 0.7
        sec = forme(L, W, C, "chaland")
        bordages(m, sec, L, ns, 3, "cypres_sombre")
        fond(m, sec, L, ns, "goudron", 6)
        extremites(m, sec, L, "cypres_sombre")
        pont_bateau(m, sec, L, ns, bois, 0.22)
        lisse_plat_bord(m, sec, L, ns)
        collision_coque(m, sec, L, 4)
        w, l = W - 1.7, L - 3.8
        yc = 0.55
        H = 2.55
        z0 = C
        o = dict(style="clins", fin=True, boiseries="peint_blanc", portes="peint_vert", volets=None, collision=False)
        n = max(2, int(l / 2.4))
        baies = [("fenetre", -l / 2 + (i + 0.5) * l / n, z0 + 0.95, 0.75, 1.0) for i in range(n)]
        mat = peint
        mur(m, l, z0, z0 + H, mat, baies, T(-w / 2, yc, 0, rz=-PI / 2), **o)
        mur(m, l, z0, z0 + H, mat, baies, T(w / 2, yc, 0, rz=PI / 2), **o)
        zf = z0 + H + w / 2 * math.tan(math.radians(22))
        mur(m, w, z0, z0 + H, mat, [("porte", -w * 0.18, z0, 0.9, 2.05), ("fenetre", w * 0.22, z0 + 0.95, 0.75, 1.0)], T(0, yc - l / 2, 0), pignon=(0, zf - z0 - H, 0), **o)
        mur(m, w, z0, z0 + H, mat, [("fenetre", 0, z0 + 0.95, 0.75, 1.0)], T(0, yc + l / 2, 0, rz=PI), pignon=(0, zf - z0 - H, 0), **o)
        m.collision(-w / 2, w / 2, yc - l / 2, yc + l / 2, z0, z0 + H)
        t = math.tan(math.radians(22))
        for sx in (-1, 1):                                            # toit à deux pans, faîtage selon y
            d = m.depuis()
            pan_de_toit(m, 0, l + 0.5, -0.0, z0 + H + 0.05 - 0.3 * t, -(w / 2 + 0.3), zf + 0.05, v["toit"])
            m.transforme(d, T(sx * (w / 2 + 0.3), yc, 0, rz=-sx * PI / 2))
        m.tube([(0, yc - l / 2 - 0.27, zf + 0.09), (0, yc + l / 2 + 0.27, zf + 0.09)], 0.06, "tole_rouillee" if v["toit"] == "tole" else "bardeau", 8)
        m.collision_points([(sx * (w / 2 + 0.3), y, z0 + H - 0.1) for sx in (-1, 1) for y in (yc - l / 2, yc + l / 2)] + [(0, y, zf) for y in (yc - l / 2, yc + l / 2)])
        m.tube([(w * 0.22, yc + l * 0.2, z0 + H), (w * 0.22, yc + l * 0.2, zf + 0.7)], 0.09, "fer_rouille", 10)
        m.tour([(0, 0.0), (0.18, 0.02), (0.0, 0.16)], 12, "fer_rouille", centre=(w * 0.22, yc + l * 0.2, zf + 0.72))
        # porche à l'avant
        yg = yc - l / 2
        for sx in (-1, 1):
            m.boite(sx * (w / 2 - 0.08) - 0.05, sx * (w / 2 - 0.08) + 0.05, yg - 1.25, yg - 1.15, z0 - 0.02, z0 + H - 0.1, "cypres")
        m.boite(-w / 2 - 0.15, w / 2 + 0.15, yg - 1.45, yg + 0.02, z0 + H - 0.08, z0 + H, "tole_rouillee", rot=(0.14, 0, 0), centre=(0, yg, z0 + H))
        rambarde(m, sec, L, 0.05, 0.22, h=0.9, pas=1.0, mat="cypres")
        tonneau_(m, w / 2 - 0.3, yc + l / 2 + 0.55, C)
        caisse_(m, -w / 2 + 0.5, yc + l / 2 + 0.6, C, 0.6, 0.2)
        cordage_love(m, -w * 0.25, -L / 2 + 0.9, C)
        for sy in (-1, 1):
            for sx in (-1, 1):
                x = sx * (W / 2 - 0.3)
                m.tube([(x, sy * (L / 2 - 0.6), C - 0.05), (x, sy * (L / 2 - 0.6), C + 0.4)], 0.08, "cypres_sombre", 8)
    else:                                                             # coque en chantier ou épave
        C = v["creux"]
        sec = forme(L, W, C, "navire")
        epave = g == "epave"
        d, nc = m.depuis(), len(m.colliders)
        phase = m.r.uniform(0, 6)
        if epave:
            jusqu = lambda t, sx: max(0.0, min(1.0, 0.55 + 0.4 * math.sin(t * 7 + phase + sx) - (0.3 if t > 0.6 and sx > 0 else 0)))
        else:
            jusqu = lambda t, sx: v["avancement"] + (0.12 if 0.25 < t < 0.75 else 0.0) * math.sin(t * 9 + sx)
        bordages(m, sec, L, ns, 8, bois, 0.06, jusqu, 0.02, 0.98, trous=0.12 if epave else 0.0)
        fond(m, sec, L, ns, bois, 3)
        m.tube([(0, y_de(L, t), sec(t)[2] - 0.06) for t in [i / 16 for i in range(17)]], 0.12, "cypres_sombre", 6)
        nm = max(8, int(L / 0.95))
        for i in range(1, nm):                                        # membrures
            t = i / nm
            for sx in (-1, 1):
                haut = 1.04
                if epave and m.r.random() < 0.35:
                    haut = m.r.uniform(0.2, 0.9)
                pts = []
                for k in range(8):
                    u = haut * k / 7
                    x, z = profil_flanc(sec, t, min(u, 1.0), sx, -0.085)
                    pts.append((x, y_de(L, t), z + max(0, u - 1.0) * C + 0.0))
                m.tube([(0.0, y_de(L, t), sec(t)[2] + 0.02)] + pts, 0.07, "cypres_sombre", 6, r1=0.05, lisse=False)
        for t in (0.015, 0.985):                                      # étrave et étambot
            f, gg, z0, z1 = sec(t)
            y = y_de(L, t)
            s = -1 if t < 0.5 else 1
            m.tube([(0, y - s * 0.7, z0 - 0.05), (0, y + s * 0.05, z0 + (z1 - z0) * 0.35), (0, y + s * 0.3, z1 + 0.45)], 0.13, "cypres_sombre", 6, lisse=False)
        if epave:
            for t in (0.3, 0.55, 0.72):
                f, gg, z0, z1 = sec(t)
                m.planche((-gg + 0.1, y_de(L, t), z0 + (z1 - z0) * 0.7), (gg * m.r.uniform(-0.2, 0.9), y_de(L, t) + m.r.uniform(-.4, .4), z0 + (z1 - z0) * m.r.uniform(0.2, 0.7)), 0.3, 0.14, "cypres_sombre", dehors=(0, 0, 1))
            for _ in range(int(L * 1.4)):
                x, y = m.r.uniform(-W * 0.72, W * 0.72), m.r.uniform(-L * 0.46, L * 0.46)
                a = m.r.uniform(0, 3.1)
                lg = m.r.uniform(0.4, 1.8)
                m.planche((x, y, 0.04), (x + lg * math.cos(a) * 0.4, y + lg * math.sin(a), m.r.uniform(0.04, 0.3)), 0.18, 0.04, "cypres_sombre", dehors=(0, 0, 1), var=0.3)
            collision_coque(m, sec, L, 5, zmax=lambda t: C * 0.55)
            roulis = m.r.choice((-1, 1)) * math.radians(v["gite"])
            from mathutils import Matrix
            place(m, d, nc, Matrix.Rotation(roulis, 4, "Y"))
            bas = min(min(p.z for p in piece.V) for piece in m.pieces[d:])
            place(m, d, nc, T(0, 0, -bas))
        else:
            zs = 0.75
            place(m, d, nc, T(0, 0, zs))
            for i in range(max(3, int(L / 2.6))):                     # tins et madriers sous la quille
                t = 0.18 + 0.66 * i / (max(3, int(L / 2.6)) - 1)
                z = zs + sec(t)[2] - 0.17
                y = y_de(L, t)
                k = max(1, int(z / 0.24))
                for j in range(k):
                    a, b = j * z / k, (j + 1) * z / k - 0.008
                    if j % 2:
                        m.boite(-0.45, 0.45, y - 0.14, y + 0.14, a, b, "cypres_sombre", fil=[1, 0, 0], var=0.3)
                    else:
                        m.boite(-0.16, 0.16, y - 0.4, y + 0.4, a, b, "cypres_sombre", fil=[0, 1, 0], var=0.3)
                for sx in (-1, 1):                                    # épontilles
                    x, zz = profil_flanc(sec, t, 0.55, sx, 0.05)
                    m.tube([(x + sx * 0.75, y, 0.06), (x, y, zs + zz)], 0.075, "pin", 8)
                    m.boite(x + sx * 0.75 - 0.2, x + sx * 0.75 + 0.2, y - 0.14, y + 0.14, 0.0, 0.07, "cypres_sombre")
                m.collision(-0.45, 0.45, y - 0.4, y + 0.4, 0, z)
            for t in (0.25, 0.7):
                for k in range(3):
                    x = -W / 2 - 0.45 - k * 0.0
                    m.planche((x - 0.0, y_de(L, t) - 1.2, 0.05 + k * 0.09), (x, y_de(L, t) + 1.2, 0.05 + k * 0.09), 0.24, 0.08, "pin", dehors=(0, 0, 1))
            for i in range(5):
                pts = []
                for t in (i / 5, (i + 1) / 5):
                    f, gg, z0, z1 = sec(t)
                    pts += [(-f, y_de(L, t), zs + z0), (f, y_de(L, t), zs + z0), (-gg, y_de(L, t), zs + z1), (gg, y_de(L, t), zs + z1)]
                m.collision_points(pts)


GAB_BATEAU = Gabarit("bateau", "Grand bateau : bac, vapeur à roue arrière, maison flottante, coque sur cale, épave",
    dict(genre=choix("bac", ["bac", "vapeur", "flottante", "coque", "epave"], "sorte de bateau"),
         longueur=nombre(14.0, 8.0, 30.0, "en m"), largeur=nombre(5.5, 3.0, 8.0, "en m"),
         peinture=choix("peint_blanc", BOIS, "coque (vapeur), abri (bac), maison (flottante)"), bois=choix("cypres", BOIS, "pont et bordé"),
         traction=choix("cable", ["cable", "perche"], "bac : à câble ou à la perche"), chargement=oui(True, "tonneaux et caisses sur le pont (bac, vapeur)"),
         cheminees=entier(1, 1, 2, "vapeur : nombre de cheminées"), nom=texte("BELLE ORLINE", 20, "vapeur : nom peint (inventé ; vide : aucun)"),
         toit=choix("tole", ["tole", "bardeau"], "maison flottante"), creux=nombre(2.6, 1.2, 3.6, "coque et épave : hauteur du bordé, en m"),
         avancement=nombre(0.55, 0.15, 1.0, "coque sur cale : part de la hauteur déjà bordée"), gite=nombre(18.0, 0.0, 35.0, "épave : inclinaison, en degrés")),
    220000, False, bateau_dims, bateau, avant_x=True, salissure="eau")


# ------------------------------------------------------------------ wagon
def wagon_dims(v):
    return (v["longueur"] + 0.5, 3.0, None)


def essieu(m, x, voie, r=0.42):
    for sy in (-1, 1):
        y = sy * voie
        m.tour([(0.08, -0.06), (r, -0.06), (r, 0.05), (r + 0.045, 0.055), (r + 0.045, 0.08), (r - 0.09, 0.08), (r - 0.09, 0.02), (0.16, 0.0), (0.12, 0.09), (0.08, 0.09)] if sy < 0 else
               [(0.08, -0.09), (0.12, -0.09), (0.16, 0.0), (r - 0.09, -0.02), (r - 0.09, -0.08), (r + 0.045, -0.08), (r + 0.045, -0.055), (r, -0.05), (r, 0.06), (0.08, 0.06)], 28, "fer_rouille", centre=(x, y, r + 0.0), axe="y", lisse=True)
    m.tube([(x, -voie - 0.18, r), (x, voie + 0.18, r)], 0.07, "fer", 10)


def bogie(m, x, voie, r=0.42):
    for dx in (-0.85, 0.85):
        essieu(m, x + dx, voie, r)
    for sy in (-1, 1):
        y = sy * (voie + 0.15)
        m.prisme([(x - 1.2, r - 0.02), (x - 1.15, r + 0.14), (x - 0.35, r + 0.32), (x + 0.35, r + 0.32), (x + 1.15, r + 0.14), (x + 1.2, r - 0.02),
                  (x + 0.5, r - 0.02), (x + 0.3, r - 0.2), (x - 0.3, r - 0.2), (x - 0.5, r - 0.02)], y - 0.05, y + 0.05, "xz", "fer", biseau=0.008)
        for dx in (-0.85, 0.85):
            m.boite(x + dx - 0.13, x + dx + 0.13, y - 0.09, y + 0.09, r - 0.13, r + 0.13, "fer_rouille", biseau=0.02)
        for dx in (-0.15, 0.0, 0.15):
            m.tube([(x + dx, y, r - 0.18), (x + dx, y, r + 0.3)], 0.055, "fer_rouille", 8)
    m.boite(x - 0.22, x + 0.22, -voie - 0.1, voie + 0.1, r + 0.22, r + 0.42, "fer", biseau=0.02)


def wagon(m, v):
    wagon_(m, v)
    place(m, 0, 0, T(0, 0, 0.045))


def wagon_(m, v):
    g, L, mat = v["genre"], v["longueur"], v["peinture"]
    hx = L / 2
    voie, r = 0.72, 0.42
    xb = hx - 2.0 if L > 7.5 else hx - 1.4
    for s in (-1, 1):
        bogie(m, s * xb, voie, r) if L > 7.5 else essieu(m, s * xb, voie, r)
        if L <= 7.5:
            for sy in (-1, 1):
                m.boite(s * xb - 0.16, s * xb + 0.16, sy * (voie + 0.14) - 0.06, sy * (voie + 0.14) + 0.06, r - 0.12, 0.999, "fer")
    zc = 1.0
    for y in (-0.95, 0.95):                                           # châssis
        m.boite(-hx, hx, y - 0.11, y + 0.11, zc - 0.0, zc + 0.24, "fer_rouille", fil=[1, 0, 0])
    m.boite(-hx, hx, -0.16, 0.16, zc - 0.04, zc + 0.2, "fer_rouille", fil=[1, 0, 0])
    for s in (-1, 1):
        m.boite(s * hx - 0.12, s * hx + 0.12, -1.45, 1.45, zc - 0.03, zc + 0.27, "cypres_sombre", fil=[0, 1, 0])
        m.boite(s * hx + s * 0.12 - 0.02 + (0 if s > 0 else -0.2), s * hx + s * 0.12 + 0.02 + (0.2 if s > 0 else 0), -0.09, 0.09, zc + 0.0, zc + 0.16, "fer", biseau=0.01)
        m.boite(s * (hx + 0.34) - 0.06, s * (hx + 0.34) + 0.06, -0.14, 0.14, zc - 0.02, zc + 0.2, "fer", biseau=0.03)
    zp = zc + 0.24
    haut = dict(couvert=2.35, betail=2.35, tombereau=1.0, plat=0.0, citerne=0.0)[g]
    n = int(L / 0.19)
    if g != "citerne":
        for i in range(n):                                            # plancher
            x = -hx + (i + 0.5) * L / n
            m.planche((x, -1.45, zp + 0.035), (x, 1.45, zp + 0.035), L / n - 0.008, 0.07, "cypres_sombre", dehors=(0, 0, 1), var=0.3, segments=2)
    zp += 0.07
    if g in ("couvert", "betail", "tombereau"):
        porte = 1.1 if g != "tombereau" else 0.0
        for sy in (-1, 1):
            y = sy * 1.4
            if g == "betail":
                k = 0
                z = zp + 0.06
                while z < zp + haut - 0.14:
                    for a, b in ((-hx + 0.04, -porte), (porte, hx - 0.04)):
                        m.planche((a, y, z + 0.07), (b, y, z + 0.07), 0.14, 0.04, mat, dehors=(0, sy, 0), var=0.25)
                    z += 0.235
            else:
                nb = int(round((2 * hx - 0.08) / 0.17))
                for i in range(nb):
                    x = -hx + 0.04 + (i + 0.5) * (2 * hx - 0.08) / nb
                    if porte and abs(x) < porte:
                        continue
                    m.planche((x, y, zp), (x, y, zp + haut), (2 * hx - 0.08) / nb - 0.007, 0.045, mat, dehors=(0, sy, 0), var=0.22, segments=2)
            ks = max(2, int(L / 1.9))
            for i in range(ks + 1):
                x = -hx + 0.05 + i * (2 * hx - 0.1) / ks
                if porte and abs(x) < porte + 0.1:
                    continue
                m.boite(x - 0.05, x + 0.05, sy * 1.46 - 0.045, sy * 1.46 + 0.045, zc + 0.05, zp + haut, "fer_rouille")
                for j in range(int((haut + 0.2) / 0.3)):
                    m.rivet((x, sy * 1.505, zc + 0.15 + j * 0.3), (0, sy, 0), "fer_rouille", 0.016)
            if g != "tombereau":
                for i in range(ks):                                   # écharpes métalliques
                    x0, x1 = -hx + 0.05 + i * (2 * hx - 0.1) / ks, -hx + 0.05 + (i + 1) * (2 * hx - 0.1) / ks
                    if abs((x0 + x1) / 2) > porte + 0.4:
                        a, b = (x0, x1) if x0 < 0 else (x1, x0)
                        m.tube([(a, sy * 1.45, zp + 0.1), (b, sy * 1.45, zp + haut - 0.1)], 0.018, "fer_rouille", 6)
            else:
                m.boite(-hx, hx, sy * 1.4 - 0.06, sy * 1.4 + 0.06, zp + haut, zp + haut + 0.06, "fer_rouille", fil=[1, 0, 0])
            m.collision(-hx, hx, y - 0.06, y + 0.06, zp, zp + haut)
            if porte:                                                 # porte coulissante sur son rail
                yp = sy * 1.53
                nb = 11
                for i in range(nb):
                    x = -porte + 0.12 + (i + 0.5) * (2 * porte - 0.24) / nb
                    if g == "couvert":
                        m.planche((x, yp, zp + 0.02), (x, yp, zp + haut - 0.08), (2 * porte - 0.24) / nb - 0.007, 0.04, mat, dehors=(0, sy, 0), var=0.3, segments=2)
                for z in (zp + 0.1, zp + haut * 0.5, zp + haut - 0.14):
                    m.boite(-porte + 0.1, porte - 0.1, yp + sy * 0.021 - 0.012, yp + sy * 0.021 + 0.012, z - 0.05, z + 0.05, "fer_rouille")
                if g == "betail":
                    for x in (-porte + 0.14, 0.0, porte - 0.14):
                        m.boite(x - 0.05, x + 0.05, yp - 0.025, yp + 0.0 + 0.005, zp + 0.02, zp + haut - 0.08, mat)
                    for z in (zp + 0.35, zp + 0.8, zp + 1.25, zp + 1.7):
                        m.planche((-porte + 0.1, yp, z), (porte - 0.1, yp, z), 0.14, 0.03, mat, dehors=(0, sy, 0))
                m.boite(-porte - 0.2, porte * 2.1, yp - 0.03, yp + 0.03, zp + haut - 0.05, zp + haut + 0.01, "fer", fil=[1, 0, 0])
        for s in (-1, 1):                                             # bouts
            x = s * (hx - 0.03)
            nb = 16
            for i in range(nb):
                y = -1.4 + (i + 0.5) * 2.8 / nb
                top = zp + haut + (0.26 * (1 - (y / 1.4) ** 2) if g != "tombereau" else 0.0)
                if g == "betail":
                    continue
                m.planche((x, y, zp), (x, y, top), 2.8 / nb - 0.007, 0.045, mat, dehors=(s, 0, 0), var=0.22, segments=2)
            if g == "betail":
                for i in range(int(haut / 0.235)):
                    z = zp + 0.1 + i * 0.235
                    m.planche((x, -1.4, z), (x, 1.4, z), 0.14, 0.04, mat, dehors=(s, 0, 0))
            for y in (-1.43, -0.45, 0.45, 1.43):
                m.boite(x + s * 0.03 - 0.035, x + s * 0.03 + 0.035, y - 0.045, y + 0.045, zc + 0.27, zp + haut, "fer_rouille")
            m.collision(x - 0.06, x + 0.06, -1.4, 1.4, zp, zp + haut)
    if g in ("couvert", "betail"):
        zt = zp + haut
        for sy in (-1, 1):                                            # toit à deux pentes faibles et passerelle
            nb = int(L / 0.55)
            for i in range(nb):
                x = -hx - 0.06 + (i + 0.5) * (L + 0.12) / nb
                m.planche((x, sy * 0.02, zt + 0.31 + (i % 2) * 0.004), (x, sy * 1.55, zt + 0.02 + (i % 2) * 0.004), (L + 0.12) / nb + 0.01, 0.035,
                          "tole_rouillee" if m.r.random() < 0.3 else "goudron", dehors=(0, sy * 0.19, 1), segments=2)
        for k in (-1, 0, 1):
            m.planche((-hx - 0.1, k * 0.19, zt + 0.375), (hx + 0.1, k * 0.19, zt + 0.375), 0.17, 0.035, "cypres", dehors=(0, 0, 1))
        m.collision_points([(sx * hx, y, z) for sx in (-1, 1) for y, z in ((-1.55, zt), (1.55, zt), (0, zt + 0.4))])
    if g == "plat":
        for sy in (-1, 1):
            for i in range(int(L / 1.6) + 1):
                x = -hx + 0.3 + i * (L - 0.6) / int(L / 1.6)
                m.boite(x - 0.07, x + 0.07, sy * 1.46 - 0.02, sy * 1.46 + 0.03, zp - 0.2, zp + 0.02, "fer_rouille")
        if v["chargement"]:
            for k, (y, z) in enumerate(((-0.85, 0.34), (-0.17, 0.34), (0.51, 0.34), (-0.5, 0.92), (0.2, 0.92))):   # grumes
                rg = 0.33 - 0.01 * k
                m.tube([(-hx + 0.6 + m.r.uniform(-.2, .2), y, zp + z - 0.01), (hx - 0.6 + m.r.uniform(-.2, .2), y, zp + z - 0.01)], rg, "cypres_sombre", 14)
                for s in (-1, 1):
                    m.tour([(0, 0), (rg * 0.93, 0), (rg * 0.93, 0.03), (0, 0.03)], 14, "pin", centre=(s * (hx - 0.6 + 0.19), y, zp + z - 0.01), axe="x")
            for x in (-hx + 1.2, hx - 1.2):
                for sy in (-1, 1):
                    m.boite(x - 0.07, x + 0.07, sy * 1.33 - 0.07, sy * 1.33 + 0.07, zp, zp + 1.1, "cypres")
                m.tube([(x + 0.1, -1.3, zp + 1.0), (x + 0.1, -0.5, zp + 1.27), (x + 0.1, 0.3, zp + 1.27), (x + 0.1, 1.3, zp + 1.0)], 0.012, "fer", 5)
            m.collision(-hx + 0.4, hx - 0.4, -1.25, 1.25, zp, zp + 1.25)
        m.collision(-hx, hx, -1.45, 1.45, zc, zp)
    if g == "citerne":
        rc = 1.15
        zz = zc + 0.24 + rc + 0.05
        m.tour([(0, 0), (rc * 0.7, 0.04), (rc * 0.95, 0.16), (rc, 0.3), (rc, L - 1.9), (rc * 0.95, L - 1.76), (rc * 0.7, L - 1.64), (0, L - 1.6)], 32, "goudron", centre=(-hx + 0.8, 0, zz), axe="x", lisse=True)
        for f in (0.14, 0.5, 0.86):
            x = -hx + 0.8 + (L - 1.6) * f
            m.tour([(rc + 0.002, -0.05), (rc + 0.022, -0.05), (rc + 0.022, 0.05), (rc + 0.002, 0.05)], 32, "fer_rouille", centre=(x, 0, zz), axe="x", lisse=True)
        for x in (-hx + 1.7, hx - 1.7):
            m.boite(x - 0.16, x + 0.16, -0.9, 0.9, zc + 0.2, zz - rc * 0.8, "cypres_sombre")
        m.tour([(0, 0), (0.42, 0), (0.42, 0.34), (0.32, 0.45), (0, 0.48)], 20, "goudron", centre=(0, 0, zz + rc - 0.04), lisse=True)
        for sy in (-1, 1):
            m.boite(-hx + 0.6, hx - 0.6, sy * 1.3 - 0.14, sy * 1.3 + 0.14, zc + 0.3, zc + 0.35, "cypres", fil=[1, 0, 0])
            pts = []
            for i in range(6):
                x = -hx + 0.7 + i * (L - 1.4) / 5
                m.tube([(x, sy * 1.4, zc + 0.3), (x, sy * 1.4, zz + 0.05)], 0.02, "fer", 6)
                pts.append((x, sy * 1.4, zz + 0.05))
            m.tube(pts, 0.022, "fer", 6)
        m.collision_points([(x, rc * math.cos(a), zz + rc * math.sin(a)) for x in (-hx + 0.8, hx - 0.8) for a in (2 * PI * k / 10 for k in range(10))])
        m.collision(-hx, hx, -1.45, 1.45, zc - 0.05, zc + 0.35)
    # échelles, mains courantes, volant de frein, marquage
    for s, sy in ((-1, -1), (1, 1)):
        x = s * (hx - 0.3)
        top = zp + (haut + 0.35 if g in ("couvert", "betail") else max(0.5, haut))
        for dx in (-0.2, 0.2):
            m.tube([(x + dx, sy * 1.53, zc - 0.25), (x + dx, sy * 1.53, top)], 0.016, "fer", 6)
        for i in range(int((top - zc + 0.25) / 0.34)):
            z = zc - 0.22 + i * 0.34
            m.tube([(x - 0.2, sy * 1.53, z), (x + 0.2, sy * 1.53, z)], 0.013, "fer", 6)
    xf = hx + 0.2
    zf = zp + (haut + 0.75 if g in ("couvert", "betail") else 1.05)
    m.tube([(xf, 0.55, zc), (xf, 0.55, zf)], 0.022, "fer", 8)
    m.tour([(0.2, 0), (0.235, 0), (0.235, 0.03), (0.2, 0.03)], 20, "fer_rouille", centre=(xf, 0.55, zf), lisse=True)
    for k in range(3):
        a = PI * k / 3
        m.tube([(xf - 0.21 * math.cos(a), 0.55 - 0.21 * math.sin(a), zf + 0.015), (xf + 0.21 * math.cos(a), 0.55 + 0.21 * math.sin(a), zf + 0.015)], 0.012, "fer_rouille", 5)
    if g == "couvert" and v["marque"]:
        m.texte(v["marque"], (-hx * 0.56, -1.525, zp + 1.55), 0.34, "peint_blanc", hx - 1.5)
        m.texte(str(1000 + m.r.randrange(900) * 7), (-hx * 0.56, -1.525, zp + 0.95), 0.24, "peint_blanc", hx - 1.5)


GAB_WAGON = Gabarit("wagon", "Wagon de chemin de fer : couvert, bétail, tombereau, plat ou citerne (longueur en x)",
    dict(genre=choix("couvert", ["couvert", "betail", "tombereau", "plat", "citerne"], "sorte de wagon"), longueur=nombre(11.6, 5.0, 13.0, "en m (moins de 7,5 : deux essieux sans bogies)"),
         peinture=choix("peint_rouge", BOIS, "caisse"), chargement=oui(False, "plat : grumes"), marque=texte("GULF & BAYOU", 16, "couvert : nom de compagnie peint (inventé ; vide : aucun)")),
    110000, False, wagon_dims, wagon)


# ------------------------------------------------------------------ tramway
def tramway_dims(v):
    return (2.7, v["longueur"] + 0.2, None)


def tramway(m, v):
    tramway_(m, v)
    place(m, 0, 0, T(0, 0, 0.045))


def tramway_(m, v):
    L, caisse, bande_ = v["longueur"], v["peinture"], v["filets"]
    hy = L / 2
    W = 1.24
    z0 = 0.85
    zb, zl, zh = z0 + 0.85, z0 + 1.9, z0 + 2.08
    for sy in (-1, 1):                                                # deux bogies et moteurs
        d, nc = m.depuis(), len(m.colliders)
        with m.ensemble("moteur"):
            bogie(m, 0.0, 0.72, 0.34)
            m.boite(-0.45, 0.45, -0.5, 0.5, 0.28, 0.66, "fer", biseau=0.08)
        place(m, d, nc, T(0, sy * (hy - 2.6), 0, rz=PI / 2))
    with m.ensemble("carrosserie"):
        m.boite(-W, W, -hy + 1.0, hy - 1.0, z0 - 0.12, z0, "email_noir")
        for sy in (-1, 1):                                            # plates-formes
            m.prisme([(-W, sy * (hy - 1.0)), (W, sy * (hy - 1.0)), (W * 0.72, sy * hy), (-W * 0.72, sy * hy)][::sy], z0 - 0.121, z0 - 0.001, "xy", "cypres_sombre")
    pas_f = 0.78
    ya, yb = -hy + 1.05, hy - 1.05
    n = int((yb - ya) / pas_f)
    pas_f = (yb - ya) / n
    for sx in (-1, 1):
        x = sx * W
        with m.ensemble("carrosserie"):
            m.boite(x - 0.03, x + 0.03, ya, yb, z0, zb, caisse, uv=None)
            for z, h, mm in ((z0 + 0.08, 0.035, bande_), (zb - 0.1, 0.035, bande_), (zb, 0.09, "cypres_sombre")):
                m.boite(x + sx * 0.034 - 0.008, x + sx * 0.034 + 0.008, ya, yb, z, z + h, mm)
            m.boite(x - 0.03, x + 0.03, ya, yb, zl, zh + 0.1, caisse)
            for i in range(n + 1):
                y = ya + i * pas_f
                m.boite(x - 0.045, x + 0.045, y - 0.05, y + 0.05, zb + 0.05, zl + 0.02, caisse)
                for z in [z0 + 0.14 + k * 0.1 for k in range(6)]:
                    m.rivet((x + sx * 0.03, y, z), (sx, 0, 0), caisse, 0.012)
        for i in range(n):
            y = ya + (i + 0.5) * pas_f
            with m.ensemble(f"vitres{sx}_{i}"):
                m.boite(x - 0.006, x + 0.006, y - pas_f / 2 + 0.06, y + pas_f / 2 - 0.06, zb + 0.1, zl - 0.02, "verre", var=0.0, biseau=0.0)
                for z in (zb + 0.07, zb + 0.62, zl - 0.04):
                    m.boite(x - 0.022, x + 0.022, y - pas_f / 2 + 0.05, y + pas_f / 2 - 0.05, z, z + 0.045, "cypres", fil=[0, 1, 0])
        d = m.depuis()
        m.texte(v["marque"], (0, 0, z0 + 0.45), 0.2, bande_, L * 0.4) if v["marque"] else None
        m.transforme(d, T(sx * (W + 0.031), 0, 0, rz=sx * PI / 2))
        m.collision(x - 0.06, x + 0.06, ya, yb, z0, zh)
    for sy in (-1, 1):                                                # bouts : tablier arrondi, pare-brise, portières
        y = sy * hy
        yc = sy * (hy - 0.02)
        with m.ensemble("carrosserie"):
            pts = [(-W, sy * (hy - 1.0)), (-W * 0.72, y - sy * 0.04), (-W * 0.3, y), (W * 0.3, y), (W * 0.72, y - sy * 0.04), (W, sy * (hy - 1.0))]
            face = pts[1:5]
            for (x0_, y0_), (x1_, y1_) in zip(face, face[1:]):
                for z0_, z1_, mm in ((z0, zb, caisse), (zl, zh + 0.1, caisse)):
                    m.piece([(x0_, y0_, z0_), (x1_, y1_, z0_), (x1_, y1_, z1_), (x0_, y0_, z1_), (x0_, y0_ - sy * 0.05, z0_), (x1_, y1_ - sy * 0.05, z0_), (x1_, y1_ - sy * 0.05, z1_), (x0_, y0_ - sy * 0.05, z1_)],
                            [[0, 1, 2, 3], [5, 4, 7, 6], [1, 5, 6, 2], [4, 0, 3, 7], [3, 2, 6, 7], [4, 5, 1, 0]], mm, biseau=0.0)
            for xx, yy in face:
                m.tube([(xx, yy - sy * 0.02, zb), (xx, yy - sy * 0.02, zl)], 0.045, caisse, 8)
            m.tube([(xx, yy + sy * 0.01, zb) for xx, yy in face], 0.04, "cypres_sombre", 8)
            m.tube([(xx, yy + sy * 0.012, z0 + 0.1) for xx, yy in face], 0.018, bande_, 6)
        for k, ((x0_, y0_), (x1_, y1_)) in enumerate(zip(face, face[1:])):
            with m.ensemble(f"vitres_bout{sy}_{k}"):
                m.piece([(x0_, y0_ - sy * 0.025, zb + 0.04), (x1_, y1_ - sy * 0.025, zb + 0.04), (x1_, y1_ - sy * 0.025, zl - 0.02), (x0_, y0_ - sy * 0.025, zl - 0.02),
                         (x0_, y0_ - sy * 0.033, zb + 0.04), (x1_, y1_ - sy * 0.033, zb + 0.04), (x1_, y1_ - sy * 0.033, zl - 0.02), (x0_, y0_ - sy * 0.033, zl - 0.02)],
                        [[0, 1, 2, 3], [5, 4, 7, 6], [1, 5, 6, 2], [4, 0, 3, 7], [3, 2, 6, 7], [4, 5, 1, 0]], "verre", biseau=0.0, var=0.0)
        for sx in (-1, 1):                                            # portières sur les pans coupés
            a, b = V(sx * W, sy * (hy - 1.0), 0), V(sx * W * 0.72, y - sy * 0.04, 0)
            u = (b - a).normalized()
            lg = (b - a).length
            d = m.depuis()
            with m.ensemble("portiere_av" if sy < 0 else "portiere_ar"):
                for s0, s1, z0_, z1_, mm in ((0.06, lg - 0.06, z0 + 0.02, z0 + 0.95, caisse), (0.06, 0.14, z0 + 0.95, zl, "cypres"), (lg - 0.14, lg - 0.06, z0 + 0.95, zl, "cypres"),
                                             (lg / 2 - 0.03, lg / 2 + 0.03, z0 + 0.95, zl, "cypres"), (0.06, lg - 0.06, zl, zl + 0.09, "cypres")):
                    m.boite(s0, s1, -0.025, 0.025, z0_, z1_, mm)
                m.boite(0.14, lg - 0.14, -0.006, 0.006, z0 + 0.95, zl, "verre", var=0.0, biseau=0.0)
                m.rivet((lg * 0.82, -0.025, z0 + 0.85), (0, -1, 0), "laiton", 0.025)
            from mathutils import Matrix
            ang = math.atan2(u.y, u.x)
            M = Matrix.Translation(a) @ Matrix.Rotation(ang, 4, "Z")
            if (M.to_3x3() @ V(0, -1, 0)).x * sx < 0:
                M = Matrix.Translation(b) @ Matrix.Rotation(ang + PI, 4, "Z")
            m.transforme(d, M)
            with m.ensemble("carrosserie"):
                m.tube([(sx * W * 0.99, sy * (hy - 1.02), z0), (sx * W * 0.99, sy * (hy - 1.02), zh)], 0.04, caisse, 8)
                m.tube([(b.x, b.y, z0), (b.x, b.y, zh)], 0.045, caisse, 8)
                m.boite(min(sx * W * 0.7, sx * (W + 0.14)), max(sx * W * 0.7, sx * (W + 0.14)), sy * (hy - 0.75) - 0.28, sy * (hy - 0.75) + 0.28, z0 - 0.55, z0 - 0.5, "cypres_sombre")
                for yy in (sy * (hy - 0.75) - 0.25, sy * (hy - 0.75) + 0.25):
                    m.tube([(sx * W * 0.82, yy, z0 - 0.1), (sx * (W + 0.02), yy, z0 - 0.52)], 0.015, "fer", 6)
        with m.ensemble("phares"):
            m.tour([(0, -0.09), (0.13, -0.09), (0.15, 0.02), (0.13, 0.045), (0, 0.045)], 18, "email_noir", centre=(0, y + sy * 0.09, z0 + 0.52), axe="y", lisse=True)
            m.tour([(0, -0.008), (0.115, -0.008), (0.115, 0.008), (0, 0.008)], 18, "verre_ambre", centre=(0, y + sy * 0.14, z0 + 0.52), axe="y")
        with m.ensemble("carrosserie"):
            m.boite(-0.42, 0.42, y - sy * 0.0 - 0.02, y + 0.02, zl + 0.04, zl + 0.26, "email_noir")
            d = m.depuis()
            m.texte(v["destination"], (0, -0.022, zl + 0.15), 0.13, "peint_blanc", 0.76) if v["destination"] else None
            m.transforme(d, T(0, y, 0, rz=0 if sy < 0 else PI))
            m.boite(-W * 0.62, W * 0.62, min(y, y + sy * 0.22), max(y, y + sy * 0.22), z0 - 0.34, z0 - 0.2, "cypres_sombre")   # tampon
            for i in range(9):                                        # chasse-pierres
                x = -0.8 + i * 0.2
                m.tube([(x, y - sy * 0.25, z0 - 0.2), (x * 1.1, y + sy * 0.12, 0.16)], 0.018, "fer", 6)
            m.tube([(-0.9, y + sy * 0.12, 0.16), (0.9, y + sy * 0.12, 0.16)], 0.025, "fer", 6)
        m.collision(-W * 0.85, W * 0.85, min(sy * (hy - 1.0), y), max(sy * (hy - 1.0), y), z0 - 0.3, zh)
    # toit à lanterneau
    with m.ensemble("carrosserie"):
        def toit(w, z, fleche, y_, mm):
            prof = [(-w, z)] + [(-w * math.cos(PI * k / 12), z + 0.04 + fleche * math.sin(PI * k / 12)) for k in range(13)] + [(w, z)]
            secs = []
            for yy, k in y_:
                secs.append([(x * k, yy, z + (zz - z) * k) for x, zz in prof])
            m.loft(secs, mm, lisse=True, biseau=0.0, var=0.04)
        toit(W + 0.08, zh + 0.1, 0.22, [(-hy + 0.02, 0.6), (-hy + 0.35, 0.9), (-hy + 1.0, 1.0), (hy - 1.0, 1.0), (hy - 0.35, 0.9), (hy - 0.02, 0.6)], "peint_creme")
        toit(W * 0.55, zh + 0.52, 0.1, [(-hy + 1.3, 0.75), (-hy + 1.7, 1.0), (hy - 1.7, 1.0), (hy - 1.3, 0.75)], "goudron")
        for sx in (-1, 1):
            m.boite(sx * W * 0.5 - 0.02, sx * W * 0.5 + 0.02, -hy + 1.7, hy - 1.7, zh + 0.28, zh + 0.53, caisse)
            for i in range(n - 1):
                y = ya + (i + 1) * pas_f
                m.boite(sx * W * 0.525 - 0.006, sx * W * 0.525 + 0.006, y - pas_f * 0.36, y + pas_f * 0.36, zh + 0.36, zh + 0.49, "verre_ambre", biseau=0.0)
    with m.ensemble("perche"):
        yt = 1.2
        m.boite(-0.2, 0.2, yt - 0.25, yt + 0.25, zh + 0.58, zh + 0.72, "fer_rouille", biseau=0.04)
        bout = (0, yt + 3.0, zh + 1.55)
        m.tube([(0, yt, zh + 0.72), bout], 0.035, "fer", 10, r1=0.022)
        m.tour([(0.02, -0.03), (0.09, -0.035), (0.06, 0), (0.09, 0.035), (0.02, 0.03)], 16, "laiton", centre=bout, axe="x", lisse=True)
        m.tube([(0, yt + 0.1, zh + 0.95), (0, yt + 0.6, zh + 0.66)], 0.02, "fer", 6)
        m.tube([bout, (0, hy + 0.04, z0 + 1.0)], 0.008, "corde", 5)
    with m.ensemble("interieur"):
        for i in range(1, n, 1):
            y = ya + i * pas_f
            for sx in (-1, 1):
                m.boite(min(sx * 0.34, sx * 1.14), max(sx * 0.34, sx * 1.14), y - 0.16, y + 0.14, z0 + 0.38, z0 + 0.45, "cypres")
                m.boite(min(sx * 0.34, sx * 1.14), max(sx * 0.34, sx * 1.14), y + 0.14, y + 0.19, z0 + 0.38, z0 + 0.95, "cypres")
                m.boite(sx * 0.74 - 0.04, sx * 0.74 + 0.04, y - 0.04, y + 0.04, z0, z0 + 0.38, "fer")
    m.collision(-W, W, -hy + 1.0, hy - 1.0, zh, zh + 0.6)


GAB_TRAMWAY = Gabarit("tramway", "Tramway électrique de 1920 à perche (cassable : vitres, phares, portières, moteur, perche)",
    dict(longueur=nombre(12.0, 9.0, 14.0, "en m"), peinture=choix("peint_vert", BOIS, "caisse"), filets=choix("peint_creme", BOIS, "filets et lettres"),
         marque=texte("CRESCENT TRACTION CO.", 24, "lettrage des flancs (inventé ; vide : aucun)"), destination=texte("BAYOU ROAD", 14, "plaque de destination")),
    160000, True, tramway_dims, tramway, avant_x=True, salissure="route")


# ------------------------------------------------------------------ boghei
def caleche_dims(v):
    return (1.75, 3.5, None)


def caleche(m, v):
    peint, roues = v["peinture"], v["roues"]
    ra, rb = 0.5, 0.62
    ya, yb = -0.45, 0.85
    for y, r in ((ya, ra), (yb, rb)):
        for sx in (-1, 1):
            d, nc = m.depuis(), len(m.colliders)
            roue_bois(m, 0.0, 0.0, r, 12, roues, 0.05)
            for p in m.pieces[d:]:
                p.groupe = f"roue{'_av' if y < 0 else '_ar'}{'g' if sx < 0 else 'd'}"
            place(m, d, nc, T(sx * 0.68, y, 0, rz=0 if sx > 0 else PI))
    with m.ensemble("caisse"):
        for y, r in ((ya, ra), (yb, rb)):
            m.tube([(-0.66, y, r), (0.66, y, r)], 0.03, "fer", 10)
            for sx in (-1, 1):                                        # ressorts à lames
                for k in range(3):
                    w = 0.3 - k * 0.07
                    m.tube([(sx * 0.42, y - w, r + 0.09 + k * 0.024), (sx * 0.42, y, r + 0.035 + k * 0.024), (sx * 0.42, y + w, r + 0.09 + k * 0.024)], 0.011, "fer", 6)
                m.tube([(sx * 0.42, y, r + 0.05), (sx * 0.42, y, 0.82)], 0.02, "fer", 6)
        for sx in (-1, 1):
            m.boite(sx * 0.42 - 0.03, sx * 0.42 + 0.03, ya - 0.3, yb + 0.25, 0.79, 0.85, roues, fil=[0, 1, 0])
    z = 0.84
    with m.ensemble("caisse"):
        n = 7
        for i in range(n):
            x = -0.52 + (i + 0.5) * 1.04 / n
            m.planche((x, -0.6, z + 0.015), (x, 1.15, z + 0.015), 1.04 / n - 0.006, 0.03, peint, dehors=(0, 0, 1))
        for sx in (-1, 1):
            m.prisme([(-0.62, z + 0.03), (-0.66, z + 0.3), (-0.55, z + 0.33), (-0.45, z + 0.14), (0.15, z + 0.14), (0.2, z + 0.42), (1.15, z + 0.42), (1.15, z + 0.03)],
                     sx * 0.52 - 0.012, sx * 0.52 + 0.012, "yz", peint, biseau=0.006)
            m.tube([(sx * 0.535, 0.2, z + 0.43), (sx * 0.535, 1.15, z + 0.43)], 0.016, "email_noir", 8)
            m.boite(sx * 0.56 - 0.09, sx * 0.56 + 0.09, -0.02, 0.2, 0.5, 0.52, "fer")
            m.tube([(sx * 0.5, 0.09, 0.52), (sx * 0.48, 0.09, z)], 0.012, "fer", 6)
        m.boite(-0.52, 0.52, 1.14, 1.165, z + 0.03, z + 0.42, peint)
        m.boite(-0.52, 0.52, -0.63, -0.605, z + 0.03, z + 0.34, peint, rot=(-0.15, 0, 0), centre=(0, -0.61, z + 0.03))
        # banquette
        m.boite(-0.5, 0.5, 0.5, 1.0, z + 0.36, z + 0.42, peint)
        m.boite(-0.48, 0.48, 0.5, 0.98, z + 0.421, z + 0.52, "cuir", biseau=0.04)
        for i in range(5):
            x = -0.48 + (i + 0.5) * 0.192
            m.boite(x - 0.094, x + 0.094, 1.0, 1.09, z + 0.52, z + 0.95, "cuir", biseau=0.035, rot=(-0.1, 0, 0), centre=(0, 1.04, z + 0.52))
        for sx in (-1, 1):
            m.tube([(sx * 0.53, 0.55, z + 0.42), (sx * 0.55, 0.55, z + 0.66), (sx * 0.55, 1.08, z + 0.7)], 0.014, "email_noir", 8)
    if v["capote"]:
        with m.ensemble("capote"):
            pivot = V(0, 0.98, z + 0.72)
            arceaux = [(0.34, -0.42), (0.62, -0.08), (0.66, 0.2)]
            secs = []
            for dz, dy in [(0.45, -0.55)] + [(0.66, -0.2), (0.69, 0.05), (0.6, 0.24), (0.34, 0.33), (0.0, 0.3)]:
                prof = [(-0.62, pivot.y + dy, pivot.z + dz * 0.82)] + [(-0.56 * math.cos(PI * k / 8), pivot.y + dy, pivot.z + dz * 0.82 + 0.02 + (dz * 0.18 + 0.02) * math.sin(PI * k / 8)) for k in range(9)] + [(0.62, pivot.y + dy, pivot.z + dz * 0.82)]
                secs.append(prof + [(x, y, zz - 0.018) for x, y, zz in reversed(prof)])
            m.loft(secs, "toile_noire", lisse=True, biseau=0.0, var=0.04, fil=(1, 0, 0))
            for dz, dy in ((0.45, -0.55), (0.69, 0.05)):
                for sx in (-1, 1):
                    m.tube([(sx * 0.58, pivot.y, z + 0.6), (sx * 0.62, pivot.y + dy, pivot.z + dz * 0.82 - 0.01)], 0.012, "email_noir", 6)
    with m.ensemble("brancards"):
        for sx in (-1, 1):
            m.tube([(sx * 0.4, ya - 0.15, ra + 0.03), (sx * 0.43, -1.1, 0.7), (sx * 0.36, -1.7, 0.78), (sx * 0.36, -2.15, 0.86)], 0.032, roues, 10, r1=0.024)
        m.tube([(-0.43, -1.05, 0.69), (0.43, -1.05, 0.69)], 0.025, roues, 8)
    with m.ensemble("lanternes"):
        for sx in (-1, 1):
            x = sx * 0.6
            m.tube([(sx * 0.52, -0.5, z + 0.2), (x, -0.5, z + 0.34)], 0.01, "fer", 6)
            m.boite(x - 0.05, x + 0.05, -0.56, -0.45, z + 0.34, z + 0.5, "email_noir", biseau=0.01)
            m.boite(x - 0.035, x + 0.035, -0.566, -0.56, z + 0.36, z + 0.48, "verre_ambre")
            m.tour([(0, 0), (0.07, 0), (0.03, 0.05), (0, 0.07)], 12, "email_noir", centre=(x, -0.505, z + 0.5))
    m.collision(-0.55, 0.55, -0.66, 1.17, 0.7, z + 0.45)
    if v["capote"]:
        m.collision(-0.62, 0.62, 0.45, 1.32, z + 0.45, z + 1.45)
    m.collision(-0.45, 0.45, -2.15, -0.66, 0.6, 0.9)


GAB_CALECHE = Gabarit("caleche", "Boghei à quatre roues et capote de cuir, sans attelage (cassable)",
    dict(peinture=choix("email_noir", BOIS + ["email_noir"], "caisse"), roues=choix("peint_rouge", BOIS, "roues et brancards"), capote=oui(True, "capote relevée")),
    60000, True, caleche_dims, caleche, avant_x=True, salissure="route")


FAMILLES = [GAB_BATEAU, GAB_WAGON, GAB_TRAMWAY, GAB_CALECHE]
