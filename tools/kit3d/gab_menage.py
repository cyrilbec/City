"""Objets de maison et de boutique des années 1920 : poêle, glacière, pompe à eau, paniers, malles, ustensiles,
horloge, téléphone, phonographe, poste de TSF, machines, balance, piano, lit, chaise, chaise à bascule, tabouret."""
import math

from gabarits import BOIS, Gabarit, T, choix, partie, place
from gab_batiments import V
from gab_objets import bornes, paroi

PI = math.pi

GENRES = ["poele", "glaciere", "pompe", "panier", "valise", "malle", "bidon_lait", "baratte", "balai", "cafetiere", "bouilloire", "poele_a_frire",
          "lampe", "horloge", "telephone", "phonographe", "radio", "machine_a_coudre", "machine_a_ecrire", "caisse_enregistreuse", "balance", "piano",
          "lit", "chaise", "chaise_bascule", "tabouret", "toupie", "cerceau", "cheval_bascule", "cubes", "train_bois", "cerf_volant", "porte"]


def finir(m, collision=True):
    """Centre le modèle au sol ; une collision à ses bornes si le gabarit n'en a pas posé."""
    x0, x1, y0, y1, z0, z1 = bornes(m)
    m.decalage = (-(x0 + x1) / 2, -(y0 + y1) / 2, -z0)
    place(m, 0, 0, T(*m.decalage))
    if collision and not m.colliders:
        m.collision(*bornes(m))


def tour_(m, x, y, z, profil, mat, n=24, lisse=True, **kw):
    m.tour(profil, n, mat, centre=(x, y, z), lisse=lisse, biseau=0.0, **kw)


def disque(m, x, y, z, r, ep, mat, axe="y", n=24, **kw):
    m.tour([(0, -ep / 2), (r, -ep / 2), (r, ep / 2), (0, ep / 2)], n, mat, centre=(x, y, z), axe=axe, biseau=0.0, **kw)


def volant(m, x, y, z, r, mat, axe="x", rayons=6, e=0.012):
    m.tour([(r - e, -e), (r, -e), (r, e), (r - e, e)], 24, mat, centre=(x, y, z), axe=axe, lisse=True, biseau=0.0)
    for k in range(rayons):
        a = 2 * PI * k / rayons
        u, v = r * math.cos(a), r * math.sin(a)
        p = {"x": (x, y + u, z + v), "y": (x + u, y, z + v), "z": (x + u, y + v, z)}[axe]
        m.tube([(x, y, z), p], e * 0.6, mat, 6)


def coffre_(m, x0, x1, y0, y1, z0, z1, mat, moulure=None):
    """Caisse de menuiserie avec socle et corniche."""
    m.boite(x0, x1, y0, y1, z0, z1, mat, biseau=0.006)
    mm = moulure or mat
    m.boite(x0 - 0.018, x1 + 0.018, y0 - 0.018, y1 + 0.018, z1, z1 + 0.028, mm, biseau=0.008)
    m.boite(x0 - 0.012, x1 + 0.012, y0 - 0.012, y1 + 0.012, z0, z0 + 0.04, mm, biseau=0.006)


def siege(m, g, bois):
    """Chaise, chaise à bascule, tabouret. Assise à 0,45 m, face à -y."""
    if g == "tabouret":
        for sx in (-1, 1):
            for sy in (-1, 1):
                m.tube([(sx * 0.19, sy * 0.19, 0), (sx * 0.12, sy * 0.12, 0.47)], 0.022, bois, 10)
        for sy in (-1, 1):
            m.tube([(-0.165, sy * 0.165, 0.16), (0.165, sy * 0.165, 0.16)], 0.012, bois, 8)
            m.tube([(sy * 0.165, -0.165, 0.2), (sy * 0.165, 0.165, 0.2)], 0.012, bois, 8)
        tour_(m, 0, 0, 0.45, [(0, 0), (0.17, 0), (0.185, 0.012), (0.18, 0.04), (0, 0.035)], bois, 28)
        return
    bascule = g == "chaise_bascule"
    z0 = 0.04 if bascule else 0.0
    h = 0.42 if bascule else 0.45
    for sx in (-1, 1):
        m.tube([(sx * 0.2, -0.19, z0), (sx * 0.2, -0.19, h)], 0.022, bois, 10)
        m.tube([(sx * 0.19, 0.2, z0), (sx * 0.185, 0.18, h), (sx * 0.19, 0.27, 1.02 if bascule else 0.93)], 0.024, bois, 10)
        for z in ((0.17,) if not bascule else (0.18,)):
            m.tube([(sx * 0.2, -0.19, z), (sx * 0.19, 0.19, z)], 0.012, bois, 8)
    for y, z in ((-0.19, 0.22), (0.2, 0.26)):
        m.tube([(-0.2, y, z), (0.2, y, z)], 0.012, bois, 8)
    for i in range(2 if not bascule else 4):                           # dossier à barreaux plats
        z = 0.6 + i * (0.105 if not bascule else 0.11)
        y = 0.18 + (z - h) * 0.19
        m.planche((-0.185, y, z), (0.185, y, z), 0.06, 0.016, bois, dehors=(0, -1, 0.2))
    # assise paillée
    for sx in (-1, 1):
        m.tube([(sx * 0.205, -0.2, h + 0.01), (sx * 0.19, 0.19, h + 0.01)], 0.019, bois, 8)
    for y in (-0.2, 0.185):
        m.tube([(-0.205, y, h + 0.01), (0.205, y, h + 0.01)], 0.019, bois, 8)
    cx, cy, demi = 0.0, -0.006, 0.196                                # paille tournée : quatre secteurs qui se rejoignent au milieu
    z_de = lambda d: h + 0.007 + 0.017 * (d / demi) ** 2
    n = 17
    for i in range(n):
        d = demi * (i + 0.6) / n
        k = m.r.uniform(-0.18, 0.18)
        for axe, s in ((0, -1), (0, 1), (1, -1), (1, 1)):
            ep = m.r.uniform(-0.0006, 0.0006)
            pts = []
            for j in range(5):
                t = -1 + j / 2
                u, w = t * d, s * d
                x, y = (cx + u, cy + w) if axe == 0 else (cx + w, cy + u)
                pts.append((x + m.r.uniform(-.0016, .0016), y + m.r.uniform(-.0016, .0016), z_de(d) + ep - 0.004 * (1 - abs(t)) * (1 - d / demi) + (0.0012 if axe else 0.0) + k * 0.004))
            m.tube(pts, 0.0062, "corde", 5, var=0.35, casse=False)
    m.boite(-demi + 0.02, demi - 0.02, cy - demi + 0.02, cy + demi - 0.02, h - 0.012, h - 0.001, "corde", biseau=0.004)
    if not bascule:                                                    # traverse haute cintrée, en tête de dossier
        yh = 0.18 + (0.875 - h) * 0.19
        pts = [(-0.2 + 0.4 * i / 8, yh + 0.02 * math.sin(PI * i / 8)) for i in range(9)]
        m.prisme(pts + [(x, y + 0.016) for x, y in pts[::-1]], 0.855, 0.915, "xy", bois, fil=(1, 0, 0), biseau=0.006)
    for sx in (-1, 1):                                                 # chevilles des assemblages
        for z in ((0.6, 0.705, 0.885) if not bascule else (0.6, 0.71, 0.82, 0.93)):
            y = 0.18 + (z - h) * 0.19
            m.tube([(sx * 0.187, y - 0.018, z), (sx * 0.187, y - 0.0262, z)], 0.0058, "cypres_sombre", 8)
        for z in (h - 0.028, 0.22 if sx < 0 else 0.2):
            m.tube([(sx * 0.2, -0.205, z), (sx * 0.2, -0.214, z)], 0.0058, "cypres_sombre", 8)
    for x0, lg in ((-0.11, 0.085), (-0.094, 0.055), (0.13, 0.07)):     # brins de paille qui pendent sous la traverse avant
        m.tube([(x0, -0.212, h - 0.006), (x0 + m.r.uniform(-.01, .01), -0.22, h - 0.006 - lg * 0.55), (x0 + m.r.uniform(-.022, .022), -0.216, h - 0.006 - lg)], 0.0022, "corde", 4, r1=0.0012, var=0.3)
    if bascule:
        for sx in (-1, 1):
            pts = [(sx * 0.2, y, 0.015 + 0.11 * (y / 0.45) ** 2) for y in (-0.42 + i * 0.84 / 12 for i in range(13))]
            m.tube(pts, 0.022, bois, 8)
            m.tube([(sx * 0.2, -0.19, h), (sx * 0.2, -0.19, 0.66)], 0.018, bois, 8)
            m.tube([(sx * 0.215, -0.25, 0.665), (sx * 0.21, 0.0, 0.665), (sx * 0.19, 0.225, 0.68)], 0.022, bois, 8)


def lit(m, bois, coul):
    """Lit à montants, matelas, couverture et oreiller. Tête vers +y."""
    L, W = 1.95, 1.3
    fer = coul in ("fer", "email_noir", "laiton")
    mat = coul if fer else bois
    for y, h in ((L / 2, 1.15), (-L / 2, 0.8)):
        for sx in (-1, 1):
            x = sx * W / 2
            if fer:
                m.tube([(x, y, 0), (x, y, h)], 0.026, mat, 10)
                tour_(m, x, y, h, [(0, 0), (0.035, 0.012), (0.03, 0.05), (0, 0.065)], "laiton", 14)
            else:
                m.boite(x - 0.045, x + 0.045, y - 0.045, y + 0.045, 0, h, mat, biseau=0.01)
                tour_(m, x, y, h, [(0, 0), (0.035, 0.012), (0.045, 0.05), (0, 0.085)], mat, 16)
        for z in ((h - 0.04, 0.55) if h > 1 else (h - 0.04,)):
            if fer:
                m.tube([(-W / 2, y, z), (W / 2, y, z)], 0.018, mat, 8)
            else:
                m.boite(-W / 2, W / 2, y - 0.022, y + 0.022, z - 0.05, z + 0.03, mat, fil=[1, 0, 0])
        for i in range(1, 9):
            x = -W / 2 + W * i / 9
            m.tube([(x, y, 0.42), (x, y, h - 0.04)], 0.01 if fer else 0.016, mat, 8)
    for sx in (-1, 1):
        m.boite(sx * W / 2 - 0.022, sx * W / 2 + 0.022, -L / 2, L / 2, 0.28, 0.4, mat, fil=[0, 1, 0])
    m.boite(-W / 2 + 0.03, W / 2 - 0.03, -L / 2 + 0.05, L / 2 - 0.05, 0.36, 0.55, "toile_rayee", biseau=0.04)
    secs = []
    for i in range(14):                                                # couverture, pans retombants
        y = -L / 2 + 0.06 + i * (L * 0.72) / 13
        pr = [(-W / 2 - 0.012, 0.34), (-W / 2 - 0.012, 0.53), (-W / 2 + 0.05, 0.575)]
        pr += [(-W / 2 + 0.05 + k * (W - 0.1) / 6, 0.575 + m.r.uniform(-.008, .008)) for k in range(1, 6)]
        pr += [(W / 2 - 0.05, 0.575), (W / 2 + 0.012, 0.53), (W / 2 + 0.012, 0.34)]
        secs.append([(x, y, z) for x, z in pr] + [(x * 0.97, y, z - 0.012) for x, z in reversed(pr)])
    m.loft(secs, "toile_bleue" if coul in ("auto", "email_bleu", "fer", "laiton", "email_noir") else coul, biseau=0.0, lisse=True)
    m.boite(-W / 2 + 0.045, W / 2 - 0.045, L / 2 - 0.62, L / 2 - 0.5, 0.56, 0.595, "toile_blanche", biseau=0.014)
    for x in (-0.29, 0.29):
        m.pierre((x, L / 2 - 0.26, 0.61), (0.25, 0.18, 0.075), "toile_blanche", bosse=0.03, biseau=0.0, var=0.03)
    m.collision(-W / 2, W / 2, -L / 2, L / 2, 0, 0.58)
    m.collision(-W / 2, W / 2, L / 2 - 0.05, L / 2 + 0.04, 0.58, 1.15)


def jouet(m, g, bois):
    """Jouets de 1920, sans aucune arme : toupie, cerceau et sa baguette, cheval à bascule, cubes, train de bois, cerf-volant."""
    if g == "toupie":
        d = m.depuis()
        tour_(m, 0, 0, 0, [(0, 0), (0.004, 0.008), (0.018, 0.03), (0.038, 0.055), (0.036, 0.066), (0.012, 0.075), (0.008, 0.095), (0, 0.098)], bois, 24)
        for z, mat in ((0.052, "peint_rouge"), (0.06, "peint_vert")):
            tour_(m, 0, 0, z, [(0.037, 0), (0.0405, 0.002), (0.037, 0.006)], mat, 24)
        m.transforme(d, T(0, 0, 0.004, rx=1.0))
        m.tube([(0.05, 0.02, 0.004), (0.1, -0.03, 0.004), (0.05, -0.09, 0.004), (-0.03, -0.07, 0.004), (-0.06, -0.01, 0.004)], 0.0022, "corde", 5)
    elif g == "cerceau":
        r = 0.34
        m.tube([(r * math.cos(2 * PI * k / 40), 0, r + 0.012 + r * math.sin(2 * PI * k / 40)) for k in range(41)], 0.011, bois, 8)
        m.tube([(0.22, -0.09, 0.011), (0.26, -0.015, 0.58)], 0.009, bois, 8)
    elif g == "cheval_bascule":
        for sy in (-1, 1):
            m.tube([(x, sy * 0.15, 0.02 + 0.13 * (x / 0.55) ** 2) for x in (-0.55 + i * 1.1 / 14 for i in range(15))], 0.022, "peint_rouge", 8)
        for x, dx in ((-0.24, -0.07), (0.22, 0.07)):
            for sy in (-1, 1):
                m.tube([(x, sy * 0.085, 0.45), (x + dx, sy * 0.15, 0.05)], 0.028, bois, 8, r1=0.022)
        for x in (-0.27, 0.27):
            m.boite(x - 0.04, x + 0.04, -0.16, 0.16, 0.06, 0.095, bois)
        m.loft([[(x, w * math.cos(a), z + h * math.sin(a)) for a in (2 * PI * k / 14 for k in range(14))] for x, w, z, h in ((-0.34, 0.05, 0.5, 0.06), (-0.27, 0.11, 0.49, 0.11), (0.0, 0.1, 0.48, 0.095), (0.22, 0.11, 0.5, 0.11), (0.31, 0.06, 0.52, 0.07))], bois, lisse=True, biseau=0.0)
        m.prisme([(0.17, 0.55), (0.31, 0.53), (0.42, 0.78), (0.54, 0.72), (0.57, 0.8), (0.4, 0.92), (0.31, 0.87)], -0.035, 0.035, "xz", bois, fil=(0, 0, 1), biseau=0.015)
        for sy in (-1, 1):
            m.prisme([(0.345, 0.89), (0.375, 0.9), (0.352, 0.97)], sy * 0.028 - 0.006, sy * 0.028 + 0.006, "xz", bois, biseau=0.002)
            disque(m, 0.45, sy * 0.037, 0.83, 0.01, 0.006, "charbon")
            m.tube([(0.52, sy * 0.042, 0.76), (0.36, sy * 0.05, 0.72), (0.18, sy * 0.09, 0.6)], 0.005, "cuir", 5)
        for i in range(60):                                            # crinière et queue
            t = i / 59
            x, z = 0.33 - 0.17 * t, 0.93 - 0.36 * t
            m.tube([(x, 0, z), (x - m.r.uniform(.03, .08), m.r.choice((-1, 1)) * m.r.uniform(.02, .07), z - m.r.uniform(.03, .1))], 0.0035, "toile", 3, var=0.4, lisse=False)
            if i % 2:
                m.tube([(-0.33, 0, 0.53), (-0.44, m.r.uniform(-.04, .04), 0.45), (-0.47 - m.r.uniform(0, .05), m.r.uniform(-.07, .07), m.r.uniform(.24, .34))], 0.0032, "toile", 3, var=0.4, lisse=False)
        m.boite(-0.11, 0.1, -0.108, 0.108, 0.565, 0.6, "cuir", biseau=0.02)
        m.collision(-0.55, 0.57, -0.17, 0.17, 0, 0.6)
        m.collision(0.17, 0.57, -0.04, 0.04, 0.6, 0.97)
    elif g == "cubes":
        c = 0.085
        for i, (x, y, k, a) in enumerate([(-0.095, 0, 0, 0.05), (0.0, 0.005, 0, -0.1), (0.097, -0.004, 0, 0.08), (-0.048, 0.0, 1, 0.12), (0.05, 0.003, 1, -0.06), (0.0, 0.0, 2, 0.2), (0.17, -0.09, 0, 0.6)]):
            d = m.depuis()
            m.boite(-c / 2, c / 2, -c / 2, c / 2, 0, c, "pin", biseau=0.006)
            m.boite(-c * 0.36, c * 0.36, -c / 2 - 0.0012, -c / 2, c * 0.14, c * 0.86, ("peint_rouge", "peint_vert", "peint_bleu", "peint_ocre")[i % 4], biseau=0.0)
            m.texte("ABCDEFG"[i], (0, -c / 2 - 0.0022, c * 0.5), c * 0.5, "peint_creme", c * 0.6)
            m.transforme(d, T(x, y, k * (c + 0.001), rz=a))
    elif g == "train_bois":
        for i, x0 in enumerate((-0.33, -0.09, 0.13)):
            m.boite(x0, x0 + 0.2, -0.05, 0.05, 0.035, 0.055, "charbon", biseau=0.003)
            for x in (x0 + 0.045, x0 + 0.155):
                for sy in (-1, 1):
                    disque(m, x, sy * 0.061, 0.03, 0.03, 0.016, "peint_rouge", "y", 18)
                    disque(m, x, sy * 0.07, 0.03, 0.007, 0.006, bois, "y", 8)
            if i:
                coul_ = ("peint_vert", "peint_bleu")[i - 1]
                for sy in (-1, 1):
                    m.boite(x0 + 0.005, x0 + 0.195, sy * 0.045 - 0.005, sy * 0.045 + 0.005, 0.055, 0.1, coul_, biseau=0.002)
                for x in (x0 + 0.01, x0 + 0.19):
                    m.boite(x - 0.005, x + 0.005, -0.04, 0.04, 0.055, 0.1, coul_, biseau=0.002)
                m.tube([(x0 - 0.04, 0, 0.045), (x0 + 0.002, 0, 0.045)], 0.005, "fer", 6)
            else:
                m.tube([(x0 + 0.02, 0, 0.09), (x0 + 0.12, 0, 0.09)], 0.036, "peint_vert", 18)
                m.boite(x0 + 0.12, x0 + 0.195, -0.045, 0.045, 0.055, 0.15, "peint_rouge", biseau=0.004)
                m.boite(x0 + 0.11, x0 + 0.205, -0.055, 0.055, 0.15, 0.16, "charbon", biseau=0.003)
                tour_(m, x0 + 0.045, 0, 0.12, [(0, 0), (0.012, 0), (0.014, 0.03), (0.022, 0.045), (0, 0.046)], "charbon", 14)
    else:                                                              # cerf-volant couché, avec sa queue
        a, b, c_, d_ = (0.0, 0.45), (-0.3, 0.12), (0.0, -0.45), (0.3, 0.12)
        for p, mat in (((a, b, (0, 0.12)), "peint_rouge"), ((a, (0, 0.12), d_), "peint_creme"), ((b, c_, (0, 0.12)), "peint_creme"), (((0, 0.12), c_, d_), "peint_rouge")):
            m.prisme(list(p), 0.008, 0.01, "xy", mat, biseau=0.0)
        m.tube([(0, 0.45, 0.014), (0, -0.45, 0.014)], 0.005, bois, 6)
        m.tube([(-0.3, 0.12, 0.014), (0.3, 0.12, 0.014)], 0.005, bois, 6)
        pts = [(0.09 * math.sin(i * 0.9), -0.45 - i * 0.09, 0.006) for i in range(9)]
        m.tube(pts, 0.002, "corde", 4)
        for x, y, z in pts[2::2]:
            m.prisme([(x - 0.05, y - 0.02), (x, y), (x - 0.05, y + 0.02)], 0.004, 0.008, "xy", "toile_blanche", biseau=0.0)
            m.prisme([(x + 0.05, y + 0.02), (x, y), (x + 0.05, y - 0.02)], 0.004, 0.008, "xy", "toile_blanche", biseau=0.0)


def porte_cabane(m, bois):
    """Porte de cabane à planches dans son dormant : loquet de bois et poignée de fer devant, barres en Z et pentures derrière.
    Parties mobiles : « vantail » (tourne sur ses gonds, côté -x, face +y) et « loquet » (porté par le vantail)."""
    w, h, z0, e = 0.91, 1.98, 0.045, 0.018
    cadre = "cypres_sombre"
    for s in (-1, 1):                                                  # montants, couvre-joints, seuil usé
        x = s * (w / 2 + 0.06)
        m.boite(x - 0.052, x + 0.052, -0.026, 0.085, 0, h + z0 + 0.006, cadre, fil=[0, 0, 1], biseau=0.008)
        m.boite(x - 0.062, x + 0.062, -0.044, -0.0265, 0.002, h + z0 + 0.05, cadre, fil=[0, 0, 1], biseau=0.004)
    m.boite(-w / 2 - 0.135, w / 2 + 0.135, -0.05, 0.09, h + z0 + 0.008, h + z0 + 0.13, cadre, fil=[1, 0, 0], biseau=0.01)
    m.boite(-w / 2 - 0.15, w / 2 + 0.15, -0.095, 0.105, h + z0 + 0.132, h + z0 + 0.158, cadre, fil=[1, 0, 0], biseau=0.006)
    m.boite(-w / 2 - 0.12, w / 2 + 0.12, -0.075, 0.1, 0.0, 0.035, cadre, fil=[1, 0, 0], biseau=0.012)
    for x in (-w / 2 - 0.06, w / 2 + 0.06):
        for z in (0.12, 0.9, h - 0.1):
            m.rivet((x, -0.0445, z), (0, -1, 0), "fer_rouille", 0.008)

    zf = h + z0 + 0.075                                                # fer à cheval porte-bonheur cloué au linteau
    arc = [(0.048 * math.cos(a_), -0.056, zf + 0.052 * math.sin(a_)) for a_ in (math.radians(-55 + 290 * i / 20) for i in range(21))]
    arc = [(x_, y_, 2 * zf - z_) for x_, y_, z_ in arc]                # ouverture en haut
    m.tube(arc, 0.0085, "fer_rouille", 8)
    for i in (2, 6, 10, 14, 18):
        m.rivet((arc[i][0], -0.063, arc[i][2]), (0, -1, 0), "fer", 0.0045)
    d = m.depuis()
    larg = (0.155, 0.135, 0.17, 0.14, 0.165, 0.145)
    x = -w / 2
    for i, lg in enumerate(larg):                                      # planches inégales, bas rongé par l'humidité
        m.planche((x + lg / 2, 0, z0 + m.r.uniform(0.0, 0.012)), (x + lg / 2, 0, z0 + h - 0.002), lg - 0.005, 2 * e, bois, dehors=(0, -1, 0), jeu=1.2, segments=4)
        x += lg
    for z in (0.26, 1.0, h - 0.2):                                     # barres clouées, visibles de dedans
        m.boite(-w / 2 + 0.03, w / 2 - 0.03, e + 0.0005, e + 0.024, z0 + z - 0.065, z0 + z + 0.065, bois, fil=[1, 0, 0], biseau=0.005)
        x = -w / 2
        for lg in larg:
            for dz in (-0.035, 0.035):
                m.rivet((x + lg / 2 + m.r.uniform(-.02, .02), -e - 0.0005, z0 + z + dz), (0, -1, 0), "fer_rouille", 0.0065)
            x += lg
    for a, b in ((0.33, 0.93), (1.07, h - 0.27)):                      # écharpes
        m.planche((-w / 2 + 0.09, e + 0.012, z0 + a), (w / 2 - 0.09, e + 0.012, z0 + b), 0.1, 0.022, bois, dehors=(0, 1, 0))
    for z in (0.26, h - 0.2):                                          # pentures forgées
        m.prisme([(-w / 2 + 0.002, z0 + z - 0.03), (-w / 2 + 0.48, z0 + z - 0.011), (-w / 2 + 0.52, z0 + z), (-w / 2 + 0.48, z0 + z + 0.011), (-w / 2 + 0.002, z0 + z + 0.03)],
                 e + 0.0245, e + 0.0295, "xz", "fer_rouille", fil=(1, 0, 0))
        m.tube([(-w / 2 - 0.004, e + 0.012, z0 + z - 0.055), (-w / 2 - 0.004, e + 0.012, z0 + z + 0.055)], 0.0125, "fer_rouille", 12)
        for k in (0.09, 0.22, 0.35):
            m.rivet((-w / 2 + k, e + 0.029, z0 + z), (0, 1, 0), "fer", 0.006)
    xp = w / 2 - 0.11                                                  # poignée en D forgée sur sa platine à bouts en losange
    for s_, z_ in ((1, 1.05), (-1, 0.85)):
        m.prisme([(xp - 0.036, z0 + z_), (xp, z0 + z_ + s_ * 0.055), (xp + 0.036, z0 + z_)], -e - 0.0045, -e - 0.0002, "xz", "fer_rouille", fil=(1, 0, 0), biseau=0.001)
    m.boite(xp - 0.03, xp + 0.03, -e - 0.0045, -e - 0.0002, z0 + 0.8505, z0 + 1.0495, "fer_rouille", biseau=0.001)
    pts = [(xp, -e - 0.004 - 0.062 * math.sin(PI * i / 16) ** 0.75, z0 + 0.862 + 0.176 * i / 16) for i in range(17)]
    m.tube(pts, 0.0125, "fer", 12)
    m.tour([(0.012, -0.018), (0.017, -0.012), (0.017, 0.012), (0.012, 0.018)], 14, "fer", centre=(xp, -e - 0.066, z0 + 0.95), lisse=True, biseau=0.0)
    for z in (0.875, 1.025, 0.82, 1.08):
        m.rivet((xp, -e - 0.0045, z0 + z), (0, -1, 0), "fer", 0.009)
    for i in range(14):                                                 # usure et griffures au bas du vantail : éclats de bois
        x_ = m.r.uniform(-w / 2 + 0.05, w / 2 - 0.05)
        m.prisme([(x_, z0 + 0.012), (x_ + m.r.uniform(.006, .016), z0 + 0.012), (x_ + 0.004, z0 + m.r.uniform(.05, .17))], -e - 0.0035, -e - 0.0004, "xz", "cypres_sombre", biseau=0.0)
    m.boite(w / 2 - 0.2, w / 2 - 0.172, -e - 0.022, -e - 0.0002, z0 + 1.062, z0 + 1.135, bois, biseau=0.004)      # guide du loquet
    m.boite(w / 2 - 0.2, w / 2 - 0.172, -e - 0.028, -e - 0.022, z0 + 1.062, z0 + 1.16, bois, biseau=0.002)
    # pièce de zinc clouée au bas du vantail, là où l'eau a pourri la planche
    xr, zr = w / 2 - 0.29, z0 + 0.035
    m.prisme([(xr, zr), (xr + 0.2, zr + 0.004), (xr + 0.196, zr + 0.135), (xr + 0.09, zr + 0.15), (xr + 0.006, zr + 0.128)], -e - 0.0062, -e - 0.0038, "xz", "zinc", biseau=0.001)
    for xx, zz in ((0.014, 0.014), (0.1, 0.012), (0.186, 0.018), (0.184, 0.12), (0.094, 0.135), (0.018, 0.115), (0.014, 0.064), (0.186, 0.07)):
        m.rivet((xr + xx, -e - 0.0062, zr + zz), (0, -1, 0), "fer_rouille", 0.0055)
    partie(m, d, "vantail")
    d = m.depuis()                                                     # loquet de bois pivotant, avec sa ficelle
    m.boite(w / 2 - 0.3, w / 2 + 0.06, -e - 0.0208, -e - 0.004, z0 + 1.078, z0 + 1.118, "chene", biseau=0.005, fil=[1, 0, 0])
    m.rivet((w / 2 - 0.275, -e - 0.021, z0 + 1.098), (0, -1, 0), "fer", 0.011)
    m.tube([(w / 2 - 0.11, -e - 0.024, z0 + 1.082), (w / 2 - 0.108, -e - 0.028, z0 + 1.06), (w / 2 - 0.085, -e - 0.012, z0 + 1.052)], 0.003, "corde", 6)
    partie(m, d, "loquet")
    d = m.depuis()                                                     # gâche clouée sur le montant
    m.boite(w / 2 + 0.028, w / 2 + 0.085, -0.062, -0.0445, z0 + 1.04, z0 + 1.074, "chene", biseau=0.003)
    m.boite(w / 2 + 0.028, w / 2 + 0.085, -0.066, -0.0625, z0 + 1.04, z0 + 1.135, "chene", biseau=0.001)
    m.collision(-w / 2 - 0.115, -w / 2 - 0.008, -0.045, 0.085, 0, h + z0 + 0.13)
    m.collision(w / 2 + 0.008, w / 2 + 0.115, -0.045, 0.085, 0, h + z0 + 0.13)
    m.collision(-w / 2 - 0.135, w / 2 + 0.135, -0.05, 0.09, h + z0 + 0.008, h + z0 + 0.158)
    m.collision(-w / 2, w / 2, -e, e, z0, z0 + h)                      # vantail fermé (la dernière boîte : celle du vantail)


def menage(m, v):
    g, bois, coul = v["genre"], v["bois"], v["couleur"]
    if g == "porte":
        porte_cabane(m, bois)
    elif g in ("toupie", "cerceau", "cheval_bascule", "cubes", "train_bois", "cerf_volant"):
        jouet(m, g, bois)
    elif g in ("chaise", "chaise_bascule", "tabouret"):
        siege(m, g, bois)
    elif g == "lit":
        lit(m, bois, coul)
    elif g == "poele":                                                 # cuisinière à bois en fonte
        for sx in (-1, 1):
            for sy in (-1, 1):
                m.tube([(sx * 0.40, sy * 0.25, 0.2), (sx * 0.44, sy * 0.29, 0.0)], 0.032, "fer", 8, r1=0.022)
        m.boite(-0.46, 0.46, -0.30, 0.30, 0.2, 0.74, "fer", biseau=0.02)
        m.boite(-0.52, 0.52, -0.34, 0.34, 0.74, 0.79, "fer", biseau=0.012)
        for x, y in ((-0.3, -0.13), (-0.02, -0.13), (-0.3, 0.13), (-0.02, 0.13)):
            disque(m, x, y, 0.795, 0.105, 0.014, "fer_rouille", "z")
        for x0, x1, z0, z1 in ((-0.42, -0.14, 0.45, 0.68), (-0.08, 0.34, 0.3, 0.66), (-0.42, -0.14, 0.24, 0.39)):
            m.boite(x0, x1, -0.325, -0.30, z0, z1, "fer", biseau=0.012)
            m.tube([(x0 + 0.05, -0.345, z1 - 0.045), (x1 - 0.05, -0.345, z1 - 0.045)], 0.008, "laiton", 6)
        m.boite(-0.52, 0.52, 0.3, 0.34, 0.79, 1.18, "fer", biseau=0.008)
        m.boite(-0.54, 0.54, 0.16, 0.36, 1.18, 1.21, "fer", biseau=0.006)
        m.tour([(0.075, 0), (0.082, 0), (0.082, 1.15), (0.075, 1.15)], 16, "fer_rouille", centre=(0.3, 0.18, 0.79), lisse=True, biseau=0.0)
        for z in (1.25, 1.62):
            m.tour([(0.08, 0), (0.092, 0), (0.092, 0.03), (0.08, 0.03)], 16, "fer", centre=(0.3, 0.18, z), lisse=True, biseau=0.0)
        m.tube([(-0.55, -0.36, 0.72), (0.55, -0.36, 0.72)], 0.012, "laiton", 8)
        for sx in (-1, 1):
            m.tube([(sx * 0.5, -0.36, 0.72), (sx * 0.5, -0.32, 0.72)], 0.01, "fer", 6)
    elif g == "glaciere":
        for sx in (-1, 1):
            for sy in (-1, 1):
                m.boite(sx * 0.33 - 0.035, sx * 0.33 + 0.035, sy * 0.21 - 0.035, sy * 0.21 + 0.035, 0, 0.12, bois)
        coffre_(m, -0.38, 0.38, -0.26, 0.26, 0.12, 1.22, bois)
        for x0, x1, z0, z1 in ((-0.33, 0.33, 0.86, 1.16), (-0.33, -0.01, 0.2, 0.82), (0.01, 0.33, 0.2, 0.82)):
            m.boite(x0, x1, -0.285, -0.262, z0, z1, bois, biseau=0.008)
            m.boite(x0 + 0.05, x1 - 0.05, -0.292, -0.286, z0 + 0.05, z1 - 0.05, bois, biseau=0.006)
            m.boite(x1 - 0.085, x1 - 0.045, -0.318, -0.293, (z0 + z1) / 2 - 0.05, (z0 + z1) / 2 + 0.05, "laiton", biseau=0.008)
            for z in (z0 + 0.07, z1 - 0.07):
                m.boite(x0 - 0.008, x0 + 0.07, -0.296, -0.287, z - 0.014, z + 0.014, "laiton", biseau=0.002)
    elif g == "pompe":                                                 # pompe à bras sur sa dalle
        m.boite(-0.36, 0.36, -0.36, 0.36, 0, 0.12, "mur_pierre", biseau=0.02)
        tour_(m, 0, 0.05, 0.12, [(0, 0), (0.14, 0), (0.14, 0.03), (0.075, 0.07), (0.062, 0.62), (0.085, 0.66), (0.085, 0.88), (0.062, 0.9), (0.04, 0.96), (0, 0.97)], "fer_rouille")
        m.tube([(0, 0.0, 0.72), (0, -0.14, 0.73), (0, -0.21, 0.68), (0, -0.22, 0.60)], 0.038, "fer_rouille", 12, r1=0.03)
        m.tube([(0, 0.05, 1.06), (0, 0.2, 1.12), (0, 0.48, 0.92), (0, 0.55, 0.78)], 0.019, "fer", 8)
        m.tube([(0, 0.05, 1.06), (0, -0.05, 1.02)], 0.022, "fer", 8)
        m.tube([(0, 0.05, 0.96), (0, 0.05, 1.08)], 0.012, "fer", 8)
        tour_(m, 0, -0.22, 0.12, [(0.11, 0), (0.135, 0.25), (0.122, 0.25), (0.1, 0.012), (0, 0.012), (0, 0)], "zinc", 26)
    elif g == "panier":
        ext = [(0.17, 0.0), (0.22, 0.1), (0.25, 0.26)]
        for k in range(22):                                            # montants
            a = 2 * PI * k / 22
            m.tube([(r * math.cos(a), r * math.sin(a), max(0.008, h)) for r, h in ext], 0.007, "corde", 5)
        for i in range(20):                                            # brins tressés
            h = 0.008 + i * 0.0132
            r = 0.17 + (0.22 - 0.17) * min(1, h / 0.1) if h < 0.1 else 0.22 + 0.03 * (h - 0.1) / 0.16
            pts = [((r + 0.006 * (-1) ** (k + i)) * math.cos(2 * PI * k / 44), (r + 0.006 * (-1) ** (k + i)) * math.sin(2 * PI * k / 44), h) for k in range(45)]
            m.tube(pts, 0.0065, "corde", 4, var=0.3, lisse=False)
        tour_(m, 0, 0, 0, [(0, 0), (0.17, 0), (0.17, 0.012), (0, 0.012)], "corde", 22)
        tour_(m, 0, 0, 0.265, [(0.238, 0), (0.25, -0.014), (0.268, 0), (0.25, 0.016)], "corde", 36)
        m.tube([(0.245 * math.cos(PI * k / 16), 0, 0.27 + 0.2 * math.sin(PI * k / 16)) for k in range(17)], 0.016, "corde", 8)
    elif g in ("valise", "malle"):
        if g == "valise":
            L, H, P, mat = 0.66, 0.42, 0.2, "cuir"
        else:
            L, H, P, mat = 0.95, 0.55, 0.52, bois
        hx, hy = L / 2, P / 2
        m.boite(-hx, hx, -hy, hy, 0.012, H * 0.7, mat, biseau=0.025)
        m.boite(-hx, hx, -hy, hy, H * 0.705, H, mat, biseau=0.035)
        for x in (-hx * 0.62, hx * 0.62):                              # sangles ou ferrures
            m.boite(x - 0.025, x + 0.025, -hy - 0.006, hy + 0.006, 0.008, H + 0.006, "cuir" if g == "malle" else "fer", biseau=0.002)
            m.boite(x - 0.03, x + 0.03, -hy - 0.014, -hy - 0.004, H * 0.62, H * 0.76, "laiton", biseau=0.004)
        for sx in (-1, 1):
            for sy in (-1, 1):
                for z in (0.035, H - 0.022):
                    m.pierre((sx * (hx - 0.012), sy * (hy - 0.012), z), (0.026, 0.026, 0.024), "laiton", bosse=0.02, biseau=0.0)
        m.boite(-0.03, 0.03, -hy - 0.016, -hy - 0.002, H * 0.6, H * 0.78, "laiton", biseau=0.004)
        if g == "valise":
            m.tube([(-0.09, 0, H - 0.005), (-0.07, 0, H + 0.045), (0.07, 0, H + 0.045), (0.09, 0, H - 0.005)], 0.015, "cuir", 8)
        else:
            zz = H * 0.55
            for sx in (-1, 1):
                m.tube([(sx * hx, -0.1, zz), (sx * (hx + 0.05), -0.08, zz - 0.02), (sx * (hx + 0.05), 0.08, zz - 0.02), (sx * hx, 0.1, zz)], 0.012, "fer", 8)
    elif g == "bidon_lait":
        tour_(m, 0, 0, 0, [(0, 0), (0.17, 0), (0.175, 0.03), (0.165, 0.05), (0.165, 0.42), (0.13, 0.49), (0.095, 0.52), (0.095, 0.6), (0.115, 0.625), (0, 0.63)], "zinc", 30)
        for z in (0.05, 0.4):
            tour_(m, 0, 0, z, [(0.164, 0), (0.178, 0.012), (0.164, 0.024)], "zinc", 30)
        tour_(m, 0, 0, 0.628, [(0, 0), (0.11, 0), (0.1, 0.035), (0.03, 0.05), (0, 0.05)], "zinc", 26)
        for sx in (-1, 1):
            m.tube([(sx * 0.115, 0, 0.6), (sx * 0.175, 0, 0.57), (sx * 0.175, 0, 0.47), (sx * 0.14, 0, 0.45)], 0.013, "zinc", 8)
    elif g == "baratte":
        for k in range(14):
            a = 2 * PI * k / 14
            m.tour([(0.165, 0), (0.12, 0.62), (0.102, 0.62), (0.147, 0)], 2, bois, a0=a + 0.012, a1=a + 2 * PI / 14 - 0.012, var=0.25, biseau=0.002)
        for z in (0.05, 0.3, 0.55):
            r = 0.165 - 0.045 * z / 0.62
            tour_(m, 0, 0, z, [(r + 0.001, 0), (r - 0.0012, 0.028), (r + 0.004, 0.028), (r + 0.006, 0)], "fer_rouille", 30)
        tour_(m, 0, 0, 0.60, [(0, 0), (0.115, 0), (0.115, 0.03), (0.04, 0.05), (0, 0.05)], bois, 22, lisse=False)
        m.tube([(0, 0, 0.6), (0.01, 0, 1.1)], 0.018, "pin", 10)
        tour_(m, 0.01, 0, 1.09, [(0, 0), (0.028, 0.012), (0.022, 0.04), (0, 0.05)], "pin", 12)
    elif g == "balai":
        m.tube([(0, 0, 0.36), (0, 0, 1.42)], 0.015, "pin", 10)
        for i in range(260):
            a, t = m.r.uniform(0, 6.3), m.r.random() ** 0.5
            x0, y0 = 0.025 * t * math.cos(a), 0.018 * t * math.sin(a)
            x1, y1 = x0 * 5.5 + m.r.uniform(-.012, .012), y0 * 2.6 + m.r.uniform(-.008, .008)
            m.tube([(x0, y0, 0.4), (x0 * 1.7, y0 * 1.4, 0.26), (x1, y1, m.r.uniform(0.0, 0.035))], 0.0032, "toile", 3, var=0.45, lisse=False)
        for z in (0.3, 0.335, 0.39):                                   # liens de corde
            r_ = 0.046 - (z - 0.3) * 0.2
            m.tube([(r_ * math.cos(2 * PI * k / 16), r_ * 0.7 * math.sin(2 * PI * k / 16), z) for k in range(17)], 0.006, "corde", 6)
    elif g in ("cafetiere", "bouilloire"):
        mat = coul if coul != "auto" else ("email_bleu" if g == "cafetiere" else "zinc")
        if g == "cafetiere":
            tour_(m, 0, 0, 0, [(0, 0), (0.09, 0), (0.095, 0.015), (0.07, 0.2), (0.062, 0.235), (0.066, 0.245), (0.045, 0.265), (0, 0.272)], mat, 28)
            tour_(m, 0, 0, 0.27, [(0, 0), (0.014, 0), (0.022, 0.022), (0.012, 0.035), (0, 0.037)], "fer", 14)
            m.tube([(0.075, 0, 0.07), (0.13, 0, 0.14), (0.15, 0, 0.215), (0.172, 0, 0.245)], 0.018, mat, 10, r1=0.009)
            m.tube([(-0.066, 0, 0.215), (-0.125, 0, 0.2), (-0.13, 0, 0.11), (-0.085, 0, 0.065)], 0.012, mat, 8)
        else:
            tour_(m, 0, 0, 0, [(0, 0), (0.095, 0), (0.125, 0.03), (0.12, 0.1), (0.085, 0.145), (0.05, 0.158), (0, 0.162)], mat, 30)
            tour_(m, 0, 0, 0.158, [(0, 0), (0.035, 0), (0.028, 0.012), (0.012, 0.02), (0.018, 0.036), (0, 0.042)], "fer", 16)
            m.tube([(0.11, 0, 0.06), (0.16, 0, 0.1), (0.2, 0, 0.165)], 0.022, mat, 10, r1=0.01)
            m.tube([(0.095 * math.cos(PI * k / 12), 0, 0.14 + 0.11 * math.sin(PI * k / 12)) for k in range(13)], 0.008, "fer", 8)
            m.tube([(-0.04, 0, 0.246), (0.04, 0, 0.246)], 0.016, "pin", 10)
    elif g == "poele_a_frire":
        tour_(m, 0, 0, 0, [(0, 0), (0.13, 0), (0.165, 0.05), (0.157, 0.052), (0.125, 0.009), (0, 0.009)], "fer", 32)
        m.prisme([(0.155, -0.02), (0.38, -0.014), (0.40, 0.0), (0.38, 0.014), (0.155, 0.02)], 0.042, 0.052, "xy", "fer", fil=(1, 0, 0), biseau=0.003)
    elif g == "lampe":                                                 # lampe à pétrole de table
        tour_(m, 0, 0, 0, [(0, 0), (0.085, 0), (0.08, 0.015), (0.022, 0.05), (0.018, 0.1), (0.055, 0.13), (0.075, 0.16), (0.06, 0.19), (0.025, 0.2), (0, 0.2)], "laiton", 30)
        tour_(m, 0, 0, 0.2, [(0, 0), (0.028, 0), (0.03, 0.035), (0, 0.035)], "laiton", 20)
        pr = [(0.03, 0.233), (0.055, 0.27), (0.05, 0.31), (0.026, 0.36), (0.025, 0.46)]
        tour_(m, 0, 0, 0, paroi(pr, 0.0025), "verre", 28)
        m.tube([(0.03, 0, 0.215), (0.055, 0, 0.215)], 0.004, "laiton", 6)
        disque(m, 0.062, 0, 0.215, 0.012, 0.006, "laiton", "x")
    elif g == "horloge":                                               # pendule de cheminée
        coffre_(m, -0.15, 0.15, -0.07, 0.07, 0.02, 0.28, bois)
        m.prisme([(-0.16, 0.308), (0.16, 0.308), (0.0, 0.42)], -0.075, 0.075, "xz", bois, biseau=0.008)
        disque(m, 0, -0.074, 0.175, 0.092, 0.008, "laiton")
        disque(m, 0, -0.079, 0.175, 0.078, 0.004, "faience")
        for k in range(12):
            a = 2 * PI * k / 12
            m.boite(0.062 * math.sin(a) - 0.0035, 0.062 * math.sin(a) + 0.0035, -0.083, -0.0815, 0.175 + 0.062 * math.cos(a) - 0.007, 0.175 + 0.062 * math.cos(a) + 0.007, "charbon", biseau=0.0)
        m.tube([(0, -0.085, 0.175), (-0.028, -0.085, 0.2)], 0.0035, "charbon", 6)
        m.tube([(0, -0.087, 0.175), (0.012, -0.087, 0.232)], 0.0028, "charbon", 6)
        for sx in (-1, 1):
            m.boite(sx * 0.12 - 0.02, sx * 0.12 + 0.02, -0.06, 0.06, 0, 0.025, bois)
    elif g == "telephone":                                             # poste mural à manivelle, sur sa planchette
        m.boite(-0.14, 0.14, 0.0, 0.02, 0.0, 0.74, bois, biseau=0.005)
        coffre_(m, -0.11, 0.11, -0.12, 0.0, 0.2, 0.62, bois)
        for sx in (-1, 1):                                             # sonneries
            tour_(m, sx * 0.047, -0.01, 0.685, [(0, 0), (0.038, 0), (0.028, 0.028), (0, 0.033)], "laiton", 18)
        m.tube([(0, -0.12, 0.5), (0, -0.17, 0.47), (0, -0.2, 0.47)], 0.014, "fer", 8)
        tour_(m, 0, -0.205, 0.47, [(0.012, -0.0), (0.042, -0.0), (0.046, 0.012), (0.012, 0.012)], "fer", 18)
        m.prisme([(-0.1, 0.19), (0.1, 0.19), (0.095, 0.2), (-0.095, 0.2)], -0.2, -0.12, "xz", bois)
        m.tube([(-0.11, -0.06, 0.45), (-0.15, -0.06, 0.45)], 0.008, "laiton", 6)
        m.tube([(-0.16, -0.06, 0.47), (-0.16, -0.06, 0.34)], 0.018, "fer", 10)
        tour_(m, -0.16, -0.06, 0.305, [(0, 0), (0.034, 0), (0.02, 0.04), (0, 0.045)], "fer", 16)
        m.tube([(-0.16, -0.06, 0.47), (-0.19, -0.05, 0.2), (-0.13, -0.04, 0.12), (-0.08, -0.06, 0.2)], 0.0045, "charbon", 5)
        volant(m, 0.135, -0.06, 0.4, 0.035, "laiton", "x", 4, 0.006)
    elif g == "phonographe":
        coffre_(m, -0.22, 0.22, -0.22, 0.22, 0.02, 0.17, bois)
        disque(m, -0.02, 0, 0.205, 0.165, 0.012, "charbon", "z", 40)
        disque(m, -0.02, 0, 0.213, 0.055, 0.004, "peint_rouge", "z")
        m.tube([(0.16, 0.12, 0.2), (0.16, 0.12, 0.27), (0.05, 0.02, 0.245), (0.04, -0.02, 0.22)], 0.01, "laiton", 8)
        m.tube([(0.16, 0.12, 0.27), (0.14, 0.18, 0.36), (0.09, 0.17, 0.46)], 0.02, "laiton", 10, r1=0.03)
        d = m.depuis()                                                 # pavillon
        tour_(m, 0, 0, 0, [(0.028, 0), (0.05, 0.1), (0.1, 0.22), (0.19, 0.3), (0.255, 0.33), (0.247, 0.334), (0.182, 0.306), (0.092, 0.226), (0.042, 0.103), (0.02, 0)], "laiton", 40)
        m.transforme(d, T(0.09, 0.17, 0.455, rz=0.25, rx=1.1))
        m.tube([(0.22, -0.05, 0.1), (0.29, -0.05, 0.1), (0.29, -0.05, 0.05)], 0.008, "fer", 8)
        m.tube([(0.29, -0.05, 0.05), (0.33, -0.05, 0.05)], 0.014, "pin", 10)
    elif g == "radio":                                                 # poste de TSF des années 1920 et son haut-parleur
        coffre_(m, -0.3, 0.2, -0.1, 0.1, 0.02, 0.21, bois)
        m.boite(-0.285, 0.185, -0.108, -0.1, 0.045, 0.195, "email_noir", biseau=0.003)
        for x, r in ((-0.21, 0.042), (-0.07, 0.042), (0.07, 0.042), (-0.14, 0.02), (0.0, 0.02), (0.135, 0.02)):
            z = 0.135 if r > 0.03 else 0.07
            disque(m, x, -0.116, z, r, 0.016, "charbon")
            disque(m, x, -0.126, z, r * 0.45, 0.008, "laiton")
        for x in (-0.24, -0.13, -0.02, 0.09):
            tour_(m, x, 0.02, 0.232, [(0, 0), (0.02, 0), (0.024, 0.03), (0.015, 0.06), (0, 0.068)], "verre_ambre", 14)
        tour_(m, 0.32, 0.0, 0.02, [(0, 0), (0.07, 0), (0.05, 0.02), (0.02, 0.05), (0, 0.05)], "fer", 24)
        m.tube([(0.32, 0.0, 0.06), (0.32, 0.03, 0.2), (0.32, -0.01, 0.27)], 0.022, "fer", 10)
        d = m.depuis()
        tour_(m, 0, 0, 0, [(0.024, 0), (0.045, 0.05), (0.09, 0.1), (0.14, 0.125), (0.134, 0.13), (0.085, 0.106), (0.04, 0.054), (0.018, 0)], "fer", 32)
        m.transforme(d, T(0.32, -0.02, 0.28, rx=PI / 2))
        m.tube([(0.2, 0.05, 0.06), (0.26, 0.08, 0.02), (0.32, 0.04, 0.03)], 0.005, "charbon", 5)
    elif g == "machine_a_coudre":                                      # table à pédale
        for sx in (-1, 1):                                             # flancs de fonte
            x = sx * 0.36
            m.tube([(x, -0.2, 0.0), (x, -0.06, 0.3), (x, -0.2, 0.7)], 0.018, "fer", 8)
            m.tube([(x, 0.2, 0.0), (x, 0.06, 0.3), (x, 0.2, 0.7)], 0.018, "fer", 8)
            m.tube([(x, -0.19, 0.03), (x, 0.19, 0.03)], 0.016, "fer", 8)
            m.tube([(x, -0.15, 0.67), (x, 0.15, 0.67)], 0.016, "fer", 8)
            m.tube([(x, -0.06, 0.3), (x, 0.06, 0.3)], 0.014, "fer", 8)
        m.tube([(-0.36, 0, 0.3), (0.36, 0, 0.3)], 0.012, "fer", 8)
        for i in range(7):
            m.boite(-0.22 + i * 0.066, -0.17 + i * 0.066, -0.12, 0.12, 0.09, 0.108, "fer", biseau=0.003)
        for y in (-0.12, 0.12):
            m.tube([(-0.23, y, 0.099), (0.24, y, 0.099)], 0.009, "fer", 6)
        volant(m, 0.3, 0, 0.3, 0.13, "fer", "x", 6, 0.014)
        m.boite(-0.45, 0.45, -0.23, 0.23, 0.7, 0.735, bois, biseau=0.008)
        for x in (-0.31, 0.31):
            m.boite(x - 0.11, x + 0.11, -0.2, 0.2, 0.58, 0.698, bois, biseau=0.006)
            disque(m, x, -0.212, 0.64, 0.014, 0.024, "laiton")
        # tête de la machine
        m.boite(-0.2, 0.2, -0.07, 0.07, 0.737, 0.775, "email_noir", biseau=0.012)
        m.tube([(0.13, 0, 0.77), (0.13, 0, 0.92), (0.08, 0, 0.955), (-0.12, 0, 0.955), (-0.155, 0, 0.93), (-0.155, 0, 0.86)], 0.034, "email_noir", 12)
        m.tube([(-0.155, 0, 0.87), (-0.155, 0, 0.778)], 0.006, "zinc", 8)
        volant(m, 0.205, 0, 0.9, 0.055, "zinc", "x", 4, 0.01)
        m.tube([(0.13, 0, 0.9), (0.2, 0, 0.9)], 0.012, "fer", 8)
        m.tube([(-0.02, 0, 0.975), (-0.02, 0, 1.02)], 0.016, "peint_rouge", 12)
        m.tube([(0.205, 0, 0.84), (0.29, 0, 0.45)], 0.004, "cuir", 5)
    elif g == "machine_a_ecrire":
        m.prisme([(-0.17, 0.015), (0.14, 0.015), (0.14, 0.16), (0.02, 0.16), (-0.17, 0.05)], -0.17, 0.17, "yz", "email_noir", fil=(1, 0, 0), biseau=0.008)
        for rang in range(4):
            for i in range(10):
                x = -0.14 + i * 0.031 + rang * 0.006
                y, z = -0.15 + rang * 0.036, 0.066 + rang * 0.025
                m.tube([(x, y + 0.01, z - 0.02), (x, y, z)], 0.0022, "zinc", 4)
                disque(m, x, y, z + 0.003, 0.012, 0.006, "faience", "z", 10)
        m.tube([(-0.23, 0.09, 0.2), (0.23, 0.09, 0.2)], 0.032, "charbon", 16)
        for sx in (-1, 1):
            disque(m, sx * 0.245, 0.09, 0.2, 0.038, 0.022, "zinc", "x")
        m.boite(-0.11, 0.11, 0.118, 0.123, 0.2, 0.36, "faience", biseau=0.0, rot=(-0.25, 0, 0), centre=(0, 0.12, 0.2))
        for sx in (-1, 1):
            tour_(m, sx * 0.09, 0.03, 0.16, [(0, 0), (0.035, 0), (0.035, 0.012), (0, 0.012)], "email_noir", 18)
        m.tube([(-0.2, 0.09, 0.22), (-0.27, 0.02, 0.25)], 0.005, "zinc", 6)
        for sx in (-1, 1):
            for sy in (-0.14, 0.11):
                tour_(m, sx * 0.14, sy, 0, [(0, 0), (0.018, 0), (0.014, 0.016), (0, 0.016)], "charbon", 10)
    elif g == "caisse_enregistreuse":
        coffre_(m, -0.24, 0.24, -0.22, 0.22, 0.02, 0.13, bois)
        m.boite(-0.17, 0.17, -0.235, -0.22, 0.055, 0.095, "laiton", biseau=0.004)
        m.prisme([(-0.19, 0.158), (0.19, 0.158), (0.19, 0.42), (0.06, 0.42), (-0.19, 0.24)], -0.21, 0.21, "yz", "laiton", fil=(1, 0, 0), biseau=0.012)
        for rang in range(4):
            for i in range(9):
                x, y, z = -0.16 + i * 0.04, -0.155 + rang * 0.052, 0.262 + rang * 0.037
                m.tube([(x, y + 0.012, z - 0.022), (x, y, z)], 0.003, "zinc", 4)
                disque(m, x, y, z + 0.004, 0.014, 0.008, "faience" if i % 3 else "charbon", "z", 10)
        m.boite(-0.19, 0.19, 0.05, 0.19, 0.42, 0.55, "laiton", biseau=0.012)
        m.boite(-0.15, 0.15, 0.043, 0.05, 0.445, 0.525, "verre", biseau=0.0)
        for i in range(4):
            m.boite(-0.12 + i * 0.065, -0.07 + i * 0.065, 0.051, 0.053, 0.46, 0.515, "faience", biseau=0.0)
        m.tube([(0.21, 0, 0.28), (0.27, 0, 0.28), (0.27, -0.06, 0.34)], 0.008, "zinc", 8)
        m.tube([(0.27, -0.06, 0.34), (0.31, -0.06, 0.34)], 0.014, bois, 10)
    elif g == "balance":                                               # balance à deux plateaux
        m.boite(-0.24, 0.24, -0.09, 0.09, 0, 0.05, bois, biseau=0.01)
        tour_(m, 0, 0, 0.05, [(0, 0), (0.055, 0), (0.03, 0.03), (0.018, 0.2), (0.03, 0.22), (0, 0.23)], "fer", 20)
        m.boite(-0.21, 0.21, -0.012, 0.012, 0.28, 0.3, "laiton", biseau=0.004)
        m.tube([(0, 0, 0.27), (0, 0, 0.37)], 0.008, "laiton", 8)
        for sx in (-1, 1):
            x = sx * 0.2
            for dx, dy in ((-0.075, 0), (0.045, 0.06), (0.045, -0.06)):
                m.tube([(x, 0, 0.29), (x + sx * dx, dy, 0.155)], 0.0022, "laiton", 4)
            tour_(m, x, 0, 0.14, [(0, 0), (0.09, 0.012), (0.1, 0.03), (0.092, 0.03), (0.085, 0.016), (0, 0.007)], "laiton", 30)
        for i, r in enumerate((0.03, 0.023, 0.017, 0.012)):
            tour_(m, -0.13 + i * 0.075, -0.12, 0, [(0, 0), (r, 0), (r, r * 1.6), (r * 0.4, r * 1.7), (r * 0.5, r * 2.1), (0, r * 2.1)], "fer", 14)
    else:                                                              # piano droit
        L, H = 1.45, 1.28
        hx = L / 2
        for sx in (-1, 1):
            m.boite(sx * hx - 0.05, sx * hx + 0.05, -0.12, 0.3, 0.06, H, bois, biseau=0.012)
            m.boite(sx * hx - 0.055, sx * hx + 0.055, -0.3, -0.12, 0.6, 0.74, bois, biseau=0.015)
            m.boite(sx * hx - 0.05, sx * hx + 0.05, -0.28, -0.19, 0.06, 0.6, bois, biseau=0.02)
            m.boite(sx * hx - 0.07, sx * hx + 0.07, -0.3, 0.31, 0, 0.06, bois, biseau=0.015)
        m.boite(-hx + 0.05, hx - 0.05, 0.02, 0.29, 0.1, H - 0.03, bois, biseau=0.004)
        m.boite(-hx - 0.07, hx + 0.07, -0.02, 0.33, H, H + 0.045, bois, biseau=0.012)
        m.boite(-hx + 0.05, hx - 0.05, -0.29, 0.019, 0.62, 0.68, bois, biseau=0.006)
        n = 36
        lt = (L - 0.16) / n
        for i in range(n):
            x = -L / 2 + 0.08 + i * lt
            m.boite(x + 0.001, x + lt - 0.001, -0.285, -0.15, 0.681, 0.7, "faience", biseau=0.002, var=0.04)
            if i % 7 not in (2, 6):
                m.boite(x + lt * 0.68, x + lt * 1.32, -0.215, -0.15, 0.701, 0.716, "charbon", biseau=0.002)
        m.boite(-hx + 0.05, hx - 0.05, -0.148, 0.019, 0.681, 0.75, bois, biseau=0.01)
        m.boite(-0.42, 0.42, 0.004, 0.019, 0.82, 1.16, bois, biseau=0.01)
        m.boite(-0.34, 0.34, -0.035, -0.01, 0.82, 0.84, bois, biseau=0.004)
        for x in (-0.08, 0.08):
            m.tube([(x, -0.02, 0.1), (x, -0.13, 0.085)], 0.014, "laiton", 8)
        m.boite(-hx + 0.05, hx - 0.05, 0.0, 0.019, 0.1, 0.6, bois, biseau=0.004)
    finir(m)


def menage_dims(v):
    return (None, None, None)


GAB_MENAGE = Gabarit("menage", "Objet de maison ou de boutique des années 1920 : lit, chaise, chaise à bascule, tabouret, jouets (sans armes), cuisinière, glacière, pompe à bras, panier, valise, malle, ustensiles, horloge, téléphone, phonographe, TSF, machines, balance, piano",
    dict(genre=choix("chaise", GENRES, "sorte d'objet"), bois=choix("chene", BOIS, "parties de bois"),
         couleur=choix("auto", ["auto", "email_bleu", "email_noir", "email_rouge", "email_vert", "zinc", "laiton", "fer", "toile_blanche"], "cafetière, bouilloire, lit (fer, laiton ou noir : lit métallique)")),
    45000, False, menage_dims, menage)


FAMILLES = [GAB_MENAGE]
