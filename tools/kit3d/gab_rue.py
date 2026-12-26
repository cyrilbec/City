"""Objets de rue, de ferme et de quai des années 1920 : réverbère, poteau télégraphique, borne d'incendie, boîte aux
lettres, barre d'attache, abreuvoir, banc, pompe à essence, fût, bicyclette, bouée, ancre, nasse, cloche, ruche,
botte de foin, charrue, étal, charrette à bras."""
import math

from gabarits import BOIS, Gabarit, T, choix, partie, place, roue_bois, texte
from gab_batiments import V
from gab_menage import disque, finir, tour_

PI = math.pi

GENRES = ["reverbere", "poteau_telegraphique", "borne_incendie", "boite_aux_lettres", "barre_attache", "abreuvoir", "banc_public", "pompe_essence",
          "fut_metal", "bicyclette", "bouee", "ancre", "nasse", "cloche", "ruche", "botte_foin", "charrue", "etal", "charrette_a_bras"]


def roue_velo(m, x, z, r):
    tour_(m, x, 0, z, [(r - 0.034, 0), (r - 0.017, -0.019), (r, 0), (r - 0.017, 0.019)], "charbon", 44, axe="y")
    tour_(m, x, 0, z, [(r - 0.05, -0.012), (r - 0.034, -0.012), (r - 0.034, 0.012), (r - 0.05, 0.012)], "zinc", 44, axe="y")
    for k in range(28):
        a = 2 * PI * k / 28
        s = 0.025 if k % 2 else -0.025
        m.tube([(x, s, z), (x + (r - 0.045) * math.cos(a), 0, z + (r - 0.045) * math.sin(a))], 0.0017, "zinc", 4, lisse=False)
    m.tube([(x, -0.05, z), (x, 0.05, z)], 0.018, "zinc", 10)


def courbe(pts, n=6):
    """Courbe douce (Catmull-Rom) passant par les points."""
    from mathutils import Vector
    P = [Vector(p) for p in pts]
    P = [P[0]] + P + [P[-1]]
    out = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t))
    return out + [P[-2]]


def nasse(m):
    """Nasse à écrevisses : cylindre de grillage couché, une goulotte en entonnoir à chaque bout, trappe de vidage sur le
    dessus (partie mobile « trappe »), boîte à appât pendue dedans, anse de corde et flotteur de liège."""
    R, L, z = 0.17, 0.66, 0.175
    f, fil, gros = "fer_rouille", 0.0016, 0.0055

    def pt(x, a, r=R):                                                  # a : angle autour de l'axe, 0 = dessus
        return (x, r * math.sin(a), z + r * math.cos(a))
    trappe = lambda x, a: 0.03 < x < 0.25 and -0.95 < (a + PI) % (2 * PI) - PI < -0.05
    for x in (-L / 2, -L / 6, L / 6, L / 2):                             # cercles
        m.tube([pt(x, 2 * PI * k / 36) for k in range(37)], gros if abs(x) > 0.3 else 0.0038, f, 8)
    for k in range(6):                                                   # baguettes
        a = 2 * PI * k / 6 + 0.45
        m.tube([pt(-L / 2, a), pt(L / 2, a)], 0.0038, f, 8)
    n_h, pas = 26, 2.55                                                  # grillage en losanges : deux familles d'hélices
    for s in (-1, 1):
        for k in range(n_h):
            a0, prec = 2 * PI * k / n_h, []
            for i in range(34):
                x = -L / 2 + L * i / 33
                a = a0 + s * pas * (x + L / 2) / R * 0.55
                if trappe(x, a):
                    if len(prec) > 1:
                        m.tube(prec, fil, "zinc" if k % 9 == 0 else f, 3, lisse=False, casse=False)
                    prec = []
                    continue
                prec.append(pt(x, a, R + 0.0012 * s))
            if len(prec) > 1:
                m.tube(prec, fil, "zinc" if k % 9 == 0 else f, 3, lisse=False, casse=False)
    for s in (-1, 1):                                                   # goulottes : cône rentrant et sa bague
        x0, x1, r1 = s * L / 2, s * (L / 2 - 0.17), 0.045
        m.tube([(x1, r1 * math.sin(2 * PI * k / 20), z + r1 * math.cos(2 * PI * k / 20)) for k in range(21)], 0.0062, "zinc", 8)
        for k in range(22):
            a = 2 * PI * k / 22
            m.tube([pt(x0, a), pt(x1, a + 0.35, r1)], fil, f, 3, lisse=False)
            m.tube([pt(x0, a), pt(x1, a - 0.35, r1)], fil, f, 3, lisse=False)
        for u in (0.34, 0.68):
            m.tube([pt(x0 + (x1 - x0) * u, 2 * PI * k / 24, R + (r1 - R) * u) for k in range(25)], fil, f, 3, lisse=False)
    d = m.depuis()                                                      # trappe : cadre cintré, grillage et crochet
    aa = [-0.95 + 0.9 * k / 10 for k in range(11)]
    haut, bas = [pt(0.03, a, R + 0.006) for a in aa], [pt(0.25, a, R + 0.006) for a in aa]
    m.tube(haut + bas[::-1] + [haut[0]], 0.0042, f, 8)
    for k in range(1, 10, 2):
        m.tube([haut[k], bas[k]], fil, f, 3, lisse=False)
    for i in range(1, 6):
        m.tube([pt(0.03 + 0.22 * i / 6, a, R + 0.006) for a in aa], fil, f, 3, lisse=False)
    m.tube([pt(0.14, -0.95, R + 0.008), pt(0.14, -1.08, R + 0.022), pt(0.14, -1.14, R + 0.004)], 0.0032, "zinc", 6)
    partie(m, d, "trappe")
    for x in (0.065, 0.215):                                            # charnières de fil
        m.tube([pt(x - 0.012, -0.05, R + 0.007), pt(x + 0.012, -0.05, R + 0.007)], 0.0065, "zinc", 8)
    m.tour([(0, -0.045), (0.04, -0.045), (0.04, 0.045), (0, 0.045)], 18, "tole", centre=(-0.07, 0, z - 0.03), lisse=True, biseau=0.0)
    m.tube([(-0.07, 0, z + 0.015), (-0.07, 0, z + R)], 0.002, "corde", 4)
    # anse de corde au-dessus, saisie au milieu
    anse = courbe([pt(-L / 6, 0.1), (-0.085, 0.012, z + R + 0.055), (-0.04, 0.004, z + R + 0.085), (0, 0, z + R + 0.09), (0.04, -0.004, z + R + 0.085), (0.085, -0.012, z + R + 0.055), pt(L / 6, 0.1)], 5)
    for k in range(2):                                                  # deux torons qui s'enroulent
        m.tube([p + type(p)((0, 0.0042 * math.cos(i * 0.9 + PI * k), 0.0042 * math.sin(i * 0.9 + PI * k))) for i, p in enumerate(anse)], 0.0056, "corde", 6, var=0.25)
    for x in (-L / 6, L / 6):
        m.tour([(0.0085, -0.014), (0.0125, -0.008), (0.0125, 0.008), (0.0085, 0.014)], 10, "corde", centre=(x, 0.017, z + R - 0.001), axe="x", lisse=True, biseau=0.0)
    # ligne, glène au sol et flotteur de liège peint
    ligne = [pt(L / 2, 1.9), (L / 2 + 0.06, 0.17, 0.04)]                 # ligne lovée au sol, jusqu'au flotteur
    for i in range(30):
        a_ = 1.6 - i * 0.42
        r_ = 0.085 - i * 0.0016
        ligne.append((L / 2 + 0.15 + r_ * math.cos(a_) * 0.9, 0.04 + r_ * math.sin(a_), 0.007 + i * 0.0006))
    ligne += [(L / 2 + 0.2, -0.09, 0.012), (L / 2 + 0.215, -0.14, 0.04)]
    m.tube(courbe(ligne, 4), 0.0052, "corde", 6, var=0.25)
    cx = L / 2 + 0.28                                                    # flotteur de liège : deux bandes peintes et sa cheville
    m.tour([(0, -0.064), (0.022, -0.06), (0.037, -0.035), (0.042, 0.0), (0.038, 0.035), (0.02, 0.06), (0, 0.064)], 20, "pin", centre=(cx, -0.14, 0.042), axe="x", lisse=True, biseau=0.0)
    for x0, x1, coul_ in ((-0.03, -0.006, "peint_rouge"), (0.008, 0.03, "peint_blanc")):
        m.tour([(0.0395, x0), (0.0432, x0), (0.0432, x1), (0.0395, x1)], 20, coul_, centre=(cx, -0.14, 0.042), axe="x", lisse=True, biseau=0.0)
    m.tube([(cx + 0.06, -0.14, 0.042), (cx + 0.095, -0.14, 0.044)], 0.008, "cypres_sombre", 8)
    xt = -L / 6                                                          # plaque de zinc du pêcheur, ligaturée au cercle
    m.boite(xt - 0.036, xt + 0.036, -R - 0.0075, -R - 0.0055, z - 0.022, z + 0.022, "zinc", biseau=0.001)
    m.texte("N° 27", (xt, -R - 0.0078, z - 0.008), 0.02, "charbon", 0.062, epais=0.001, serif=False)
    for sx in (-1, 1):
        m.tube([(xt + sx * 0.03, -R - 0.008, z + 0.012), (xt + sx * 0.03, -R + 0.006, z + 0.03), (xt + sx * 0.022, -R - 0.006, z + 0.028)], 0.0016, "fer", 5)
    for i in range(16):                                                  # herbes du bayou accrochées au bas du grillage
        x0 = m.r.choice((-0.26, -0.2, 0.12, 0.27)) + m.r.uniform(-0.03, 0.03)
        a0 = PI + m.r.uniform(-0.5, 0.5)
        p0 = pt(x0, a0, R + 0.002)
        p1 = (p0[0] + m.r.uniform(-.02, .02), p0[1] * 1.08 + m.r.uniform(-.012, .012), max(0.008, p0[2] - m.r.uniform(0.008, 0.03)))
        p2 = (p1[0] + m.r.uniform(-.035, .035), p1[1] + m.r.uniform(-.02, .02), max(0.004, p1[2] - m.r.uniform(0.01, 0.045)))
        m.tube([p0, p1, p2], 0.0026, "peint_vert", 4, r1=0.0006, var=0.5, lisse=False)
    m.cabosse(0, 0.0032, 9.0)                                            # grillage façonné à la main
    m.collision(-L / 2, L / 2, -R, R, 0.0, z + R)


def rue(m, v):
    g, coul, bois = v["genre"], v["couleur"], v["bois"]
    if g == "reverbere":
        tour_(m, 0, 0, 0, [(0, 0), (0.2, 0), (0.2, 0.08), (0.13, 0.16), (0.11, 0.6), (0.14, 0.64), (0.1, 0.7), (0.06, 3.0), (0.085, 3.05), (0.05, 3.1), (0, 3.1)], "fer", 16, lisse=False)
        for k in range(4):
            a = PI / 4 + PI / 2 * k
            c, s = math.cos(a), math.sin(a)
            m.tube([(0.1 * c, 0.1 * s, 3.1), (0.23 * c, 0.23 * s, 3.55)], 0.012, "fer", 6)
        m.tour([(0.11, 0.0), (0.215, 0.44), (0.21, 0.44), (0.105, 0.0)], 4, "verre_ambre", centre=(0, 0, 3.11), a0=PI / 4, a1=PI / 4 + 2 * PI, biseau=0.0)
        m.tour([(0, 3.55), (0.31, 3.56), (0.12, 3.68), (0.1, 3.72), (0.04, 3.74), (0.03, 3.82), (0, 3.84)], 4, "fer", a0=PI / 4, a1=PI / 4 + 2 * PI, biseau=0.006)
        m.tube([(-0.28, 0, 2.62), (0.28, 0, 2.62)], 0.018, "fer", 8)
        m.collision(-0.14, 0.14, -0.14, 0.14, 0, 3.1)
    elif g == "poteau_telegraphique":
        m.tube([(0, 0, 0), (0.02, 0, 4.0), (0, 0, 8.6)], 0.155, "cypres_sombre", 14, r1=0.1)
        for z, L in ((8.25, 1.9), (7.65, 1.6)):
            m.boite(-L / 2, L / 2, -0.16, -0.075, z - 0.055, z + 0.055, "cypres_sombre", fil=[1, 0, 0])
            for sx in (-1, 1):
                m.tube([(sx * L * 0.3, -0.13, z - 0.05), (0, -0.12, z - 0.42)], 0.012, "fer_rouille", 5)
                for x in (sx * L * 0.45, sx * L * 0.28, sx * L * 0.13):
                    m.tube([(x, -0.118, z + 0.05), (x, -0.118, z + 0.13)], 0.012, "pin", 6)
                    tour_(m, x, -0.118, z + 0.12, [(0, 0), (0.038, 0), (0.042, 0.03), (0.026, 0.05), (0.03, 0.07), (0, 0.09)], "verre_vert", 10)
        for i in range(14):
            z = 3.0 + i * 0.38
            s = -1 if i % 2 else 1
            m.tube([(s * 0.1, 0, z), (s * 0.26, 0, z + 0.015)], 0.011, "fer_rouille", 6)
        m.collision(-0.16, 0.16, -0.16, 0.16, 0, 8.6)
    elif g == "borne_incendie":
        mat = coul if coul != "auto" else "email_rouge"
        tour_(m, 0, 0, 0, [(0, 0), (0.19, 0), (0.19, 0.05), (0.13, 0.08), (0.12, 0.55), (0.16, 0.57), (0.16, 0.62), (0.13, 0.64), (0.12, 0.72), (0.07, 0.8), (0, 0.82)], mat, 24)
        for x, y, ax, r in ((-0.15, 0, "x", 0.062), (0.15, 0, "x", 0.062), (0, -0.15, "y", 0.082)):
            disque(m, x, y, 0.42, r, 0.08, mat, ax)
            disque(m, x * 1.35, y * 1.35, 0.42, r * 0.7, 0.035, "fer", ax, 8)
        tour_(m, 0, 0, 0.815, [(0, 0), (0.035, 0), (0.035, 0.045), (0, 0.05)], "fer", 6, lisse=False)
        for k in range(8):
            a = 2 * PI * k / 8
            m.rivet((0.16 * math.cos(a), 0.16 * math.sin(a), 0.62), (0, 0, 1), "fer", 0.012)
    elif g == "boite_aux_lettres":                                     # sur poteau, à la campagne
        m.boite(-0.05, 0.05, -0.05, 0.05, 0, 1.05, "cypres_sombre", fil=[0, 0, 1])
        m.boite(-0.09, 0.09, -0.26, 0.26, 1.05, 1.08, bois)
        arc = [(-0.11, 1.081), (0.11, 1.081)] + [(0.11 * math.cos(PI * k / 10), 1.2 + 0.11 * math.sin(PI * k / 10)) for k in range(11)]
        m.prisme(arc, -0.27, 0.27, "xz", coul if coul != "auto" else "zinc", biseau=0.006)
        m.prisme([(x * 0.9, 1.09 + (z - 1.09) * 0.9) for x, z in arc], -0.285, -0.271, "xz", "fer_rouille", biseau=0.002)
        m.tube([(0, -0.29, 1.27), (0, -0.305, 1.27)], 0.012, "fer", 8)
        m.boite(0.113, 0.122, 0.05, 0.07, 1.16, 1.42, "peint_rouge")
        m.boite(0.114, 0.121, 0.071, 0.17, 1.36, 1.42, "peint_rouge")
        if v["texte"]:
            d = m.depuis()
            m.texte(v["texte"], (0, -0.001, 1.17), 0.052, "charbon", 0.4)
            m.transforme(d, T(-0.111, 0, 0, rz=-PI / 2))
    elif g == "barre_attache":
        for x in (-1.15, 0, 1.15):
            m.tube([(x, 0, 0), (x, 0, 1.02)], 0.075, "cypres_sombre", 10, r1=0.065)
            m.collision(x - 0.08, x + 0.08, -0.08, 0.08, 0, 1.02)
            if x:
                m.tour([(0.033, -0.006), (0.045, -0.006), (0.045, 0.006), (0.033, 0.006)], 16, "fer_rouille", centre=(x, -0.105, 0.8), axe="y", biseau=0.0)
        m.tube([(-1.32, 0, 1.08), (-0.4, 0.008, 1.075), (0.5, -0.006, 1.085), (1.32, 0, 1.08)], 0.062, bois, 10)
        m.collision(-1.32, 1.32, -0.065, 0.065, 1.0, 1.14)
    elif g == "abreuvoir":
        for x in (-0.65, 0.65):
            m.boite(x - 0.09, x + 0.09, -0.27, 0.27, 0, 0.16, "cypres_sombre", fil=[0, 1, 0])
        m.boite(-0.95, 0.95, -0.2, 0.2, 0.16, 0.2, "cypres_sombre", fil=[1, 0, 0])
        for sy in (-1, 1):
            m.prisme([(sy * 0.2, 0.2), (sy * 0.245, 0.2), (sy * 0.325, 0.52), (sy * 0.28, 0.52)], -0.93, 0.93, "yz", bois, fil=(1, 0, 0), biseau=0.006)
        for sx in (-1, 1):
            m.prisme([(-0.245, 0.195), (0.245, 0.195), (0.325, 0.53), (-0.325, 0.53)], sx * 0.95 - 0.025, sx * 0.95 + 0.025, "yz", bois, fil=(0, 1, 0), biseau=0.006)
            x = sx * 0.8
            m.prisme([(-0.255, 0.21), (0.255, 0.21), (0.335, 0.525), (0.32, 0.525), (0.245, 0.222), (-0.245, 0.222), (-0.32, 0.525), (-0.335, 0.525)], x - 0.025, x + 0.025, "yz", "fer_rouille", biseau=0.0)
        m.prisme([(-0.262, 0.43), (0.262, 0.43), (0.263, 0.437), (-0.263, 0.437)], -0.924, 0.924, "yz", "verre", biseau=0.0)
        m.collision(-0.98, 0.98, -0.33, 0.33, 0, 0.53)
    elif g == "banc_public":
        for sx in (-1, 1):
            x = sx * 0.78
            m.tube([(x, -0.22, 0), (x, -0.19, 0.43), (x, -0.23, 0.62), (x, -0.1, 0.66), (x, 0.17, 0.62)], 0.022, "fer", 8)
            m.tube([(x, 0.2, 0), (x, 0.17, 0.43), (x, 0.27, 0.9)], 0.024, "fer", 8)
            m.tube([(x, -0.19, 0.41), (x, 0.17, 0.41)], 0.022, "fer", 8)
        for i in range(5):
            y = -0.2 + i * 0.09
            m.planche((-0.86, y, 0.445), (0.86, y, 0.445), 0.075, 0.028, bois, dehors=(0, 0, 1))
        for i in range(3):
            z, y = 0.58 + i * 0.12, 0.188 + i * 0.027
            m.planche((-0.86, y, z), (0.86, y, z), 0.09, 0.026, bois, dehors=(0, -1, 0.25))
        m.collision(-0.86, 0.86, -0.24, 0.2, 0, 0.46)
        m.collision(-0.86, 0.86, 0.14, 0.29, 0.46, 0.9)
    elif g == "pompe_essence":                                         # pompe à bocal de verre
        mat = coul if coul != "auto" else "email_rouge"
        tour_(m, 0, 0, 0, [(0, 0), (0.28, 0), (0.28, 0.08), (0.19, 0.14), (0.15, 1.3), (0.19, 1.36), (0.19, 1.42), (0, 1.42)], mat, 28)
        m.boite(-0.09, 0.09, -0.19, -0.14, 0.45, 0.95, mat, biseau=0.012)
        tour_(m, 0, 0, 1.42, [(0, 0), (0.17, 0), (0.17, 0.62), (0.162, 0.62), (0.162, 0.012), (0, 0.012)], "verre", 28)
        tour_(m, 0, 0, 1.43, [(0, 0), (0.158, 0), (0.158, 0.4), (0, 0.4)], "verre_ambre", 28)
        for k in range(4):
            a = PI / 4 + PI / 2 * k
            m.tube([(0.185 * math.cos(a), 0.185 * math.sin(a), 1.4), (0.185 * math.cos(a), 0.185 * math.sin(a), 2.08)], 0.011, "fer", 6)
        tour_(m, 0, 0, 2.04, [(0, 0), (0.21, 0), (0.19, 0.06), (0.06, 0.12), (0, 0.13)], mat, 28)
        disque(m, 0, 0, 2.34, 0.18, 0.09, "faience", "y", 36)
        tour_(m, 0, 0, 2.34, [(0.178, -0.055), (0.195, -0.055), (0.195, 0.055), (0.178, 0.055)], mat, 36, axe="y")
        m.tube([(0, 0, 2.15), (0, 0, 2.18)], 0.04, mat, 10)
        if v["texte"]:
            m.texte(v["texte"], (0, -0.046, 2.34), 0.07, "peint_rouge" if mat != "email_rouge" else "charbon", 0.3)
        m.tube([(0.16, 0, 1.25), (0.3, -0.04, 1.1), (0.36, -0.08, 0.5), (0.3, -0.14, 0.35), (0.24, -0.16, 0.7), (0.2, -0.16, 1.0)], 0.022, "charbon", 8)
        m.tube([(0.2, -0.16, 1.0), (0.18, -0.2, 1.1), (0.14, -0.24, 1.1)], 0.018, "laiton", 8)
        m.collision(-0.28, 0.28, -0.28, 0.28, 0, 2.5)
    elif g == "fut_metal":
        mat = coul if coul != "auto" else "fer_rouille"
        d = m.depuis()
        tour_(m, 0, 0, 0, [(0, 0.015), (0.28, 0.015), (0.285, 0), (0.3, 0), (0.29, 0.03), (0.29, 0.86), (0.3, 0.89), (0.285, 0.89), (0.28, 0.875), (0, 0.875)], mat, 36, var=0.05)
        for z in (0.3, 0.59):
            tour_(m, 0, 0, z, [(0.289, -0.024), (0.306, 0), (0.289, 0.024)], mat, 36, var=0.2)
        m.cabosse(d, 0.007, 3.5)
        tour_(m, 0.17, 0.05, 0.874, [(0, 0), (0.035, 0), (0.035, 0.016), (0, 0.016)], "fer", 8, lisse=False)
    elif g == "bicyclette":
        r, mat = 0.35, coul if coul != "auto" else "email_noir"
        xa, xb = -0.56, 0.56
        roue_velo(m, xa, r, r)
        roue_velo(m, xb, r, r)
        ped, selle, col = (0.08, r - 0.04), (0.2, 0.86), (-0.34, 0.86)

        def barre(p, q, e=0.015, y=0.0):
            m.tube([(p[0], y, p[1]), (q[0], y, q[1])], e, mat, 8)

        barre(ped, selle)
        barre(ped, (-0.33, 0.74))
        barre(col, selle, 0.014)
        barre(col, (-0.33, 0.74), 0.022)
        for s in (-0.04, 0.04):
            barre((xb, r), ped, 0.009, s * 0.7)
            barre((xb, r), (0.19, 0.83), 0.009, s * 0.7)
            barre((xa, r), (-0.36, 0.74), 0.011, s)
        m.tube([(-0.36, -0.045, 0.74), (-0.36, 0.045, 0.74)], 0.012, mat, 8)
        m.tube([(-0.34, 0, 0.84), (-0.32, 0, 1.0), (-0.36, 0, 1.02)], 0.013, "zinc", 8)
        for s in (-1, 1):
            m.tube([(-0.36, 0, 1.02), (-0.38, s * 0.2, 1.03), (-0.28, s * 0.25, 1.0), (-0.2, s * 0.25, 0.97)], 0.011, "zinc", 8)
            m.tube([(-0.27, s * 0.25, 0.995), (-0.19, s * 0.25, 0.967)], 0.017, "cuir", 8)
        m.tube([(0.19, 0, 0.83), (0.215, 0, 0.92)], 0.012, "zinc", 8)
        m.loft([[(x, -w, 0.93), (x, 0, 0.955), (x, w, 0.93), (x, 0, 0.918)] for x, w in ((0.09, 0.015), (0.17, 0.03), (0.25, 0.075), (0.31, 0.07))], "cuir", biseau=0.006)
        tour_(m, ped[0], -0.05, ped[1], [(0.085, -0.004), (0.105, -0.004), (0.105, 0.004), (0.085, 0.004)], "fer", 32, axe="y")
        disque(m, xb, -0.05, r, 0.045, 0.008, "fer", "y")
        for s in (1, -1):
            m.tube([(ped[0], -0.05, ped[1] + s * 0.103), (xb, -0.05, r + s * 0.044)], 0.0055, "fer", 6)
        for s in (-1, 1):
            m.tube([(ped[0], s * 0.07, ped[1]), (ped[0] + s * 0.13, s * 0.07, ped[1] - s * 0.11)], 0.01, "zinc", 6)
            m.boite(ped[0] + s * 0.13 - 0.04, ped[0] + s * 0.13 + 0.04, s * 0.08 - 0.008 + (0 if s > 0 else -0.07), s * 0.08 + 0.008 + (0.07 if s > 0 else 0), ped[1] - s * 0.11 - 0.014, ped[1] - s * 0.11 + 0.014, "charbon")
        m.collision(-0.9, 0.9, -0.14, 0.14, 0, 1.0)
    elif g == "bouee":                                                 # bouée de chenal en tôle
        mat = coul if coul != "auto" else "email_rouge"
        tour_(m, 0, 0, 0, [(0, 0), (0.2, 0.02), (0.42, 0.3), (0.45, 0.48), (0.42, 0.62), (0.14, 1.25), (0.09, 1.3), (0, 1.3)], mat, 30)
        for z in (0.34, 0.6):
            r = 0.44 if z < 0.5 else 0.43
            tour_(m, 0, 0, z, [(r, 0), (r + 0.016, 0.02), (r - 0.004, 0.04)], "fer_rouille", 30)
        for k in range(3):
            a = 2 * PI * k / 3
            m.tube([(0.08 * math.cos(a), 0.08 * math.sin(a), 1.29), (0.13 * math.cos(a), 0.13 * math.sin(a), 1.62), (0, 0, 1.75)], 0.014, "fer", 6)
        tour_(m, 0, 0, 1.42, [(0, 0), (0.07, 0), (0.07, 0.14), (0, 0.17)], "verre_ambre", 16)
    elif g == "ancre":
        mat = "fer_rouille"
        m.tube([(-0.75, 0, 0.09), (0.7, 0, 0.09)], 0.055, mat, 10, r1=0.045)
        m.tube([(-0.75 + 0.3 * (abs(k) / 8) ** 2, 0.55 * k / 8, 0.09) for k in range(-8, 9)], 0.05, mat, 10)
        for s in (-1, 1):
            m.prisme([(-0.5, s * 0.55), (-0.32, s * 0.62), (-0.22, s * 0.47), (-0.42, s * 0.45)], 0.07, 0.11, "xy", mat, biseau=0.012)
        m.tube([(0.56, -0.36, 0.14), (0.56, 0.36, 0.14)], 0.032, mat, 8)
        m.tour([(0.09, -0.022), (0.135, -0.022), (0.135, 0.022), (0.09, 0.022)], 20, mat, centre=(0.8, 0, 0.09), biseau=0.0, lisse=True)
        for k in range(9):                                             # quelques maillons
            tour_(m, 0.95 + k * 0.085, 0.05 * math.sin(k * 0.9), 0.03 + (0.015 if k % 2 else 0), [(0.038, -0.009), (0.056, -0.009), (0.056, 0.009), (0.038, 0.009)], mat, 14, axe="y" if k % 2 else "z")
    elif g == "nasse":
        nasse(m)
    elif g == "cloche":                                                # cloche de ferme sur sa potence
        for sx in (-1, 1):
            m.boite(sx * 0.45 - 0.055, sx * 0.45 + 0.055, -0.055, 0.055, 0, 2.0, "cypres_sombre", fil=[0, 0, 1])
            for sy in (-1, 1):
                m.planche((sx * 0.45, 0.0, 0.62), (sx * 0.45, sy * 0.4, 0.04), 0.09, 0.06, "cypres_sombre", dehors=(1, 0, 0))
        m.boite(-0.55, 0.55, -0.065, 0.065, 2.0, 2.12, "cypres_sombre", fil=[1, 0, 0])
        tour_(m, 0, 0, 1.52, [(0.23, 0.0), (0.235, 0.025), (0.18, 0.1), (0.15, 0.26), (0.11, 0.34), (0, 0.36), (0, 0.33), (0.095, 0.31), (0.13, 0.25), (0.158, 0.1), (0.205, 0.015)], "laiton" if coul == "laiton" else "fer", 30)
        m.boite(-0.09, 0.09, -0.04, 0.04, 1.87, 2.0, "fer", biseau=0.015)
        m.tube([(0, 0, 1.85), (0, 0, 1.58)], 0.012, "fer", 6)
        tour_(m, 0, 0, 1.53, [(0, 0), (0.035, 0.025), (0, 0.06)], "fer", 12)
        m.tube([(0, 0, 1.56), (0.02, 0, 1.0), (0.4, -0.06, 0.9)], 0.009, "corde", 6)
        for sx in (-1, 1):
            m.collision(sx * 0.45 - 0.06, sx * 0.45 + 0.06, -0.06, 0.06, 0, 2.0)
        m.collision(-0.55, 0.55, -0.07, 0.07, 2.0, 2.12)
    elif g == "ruche":
        mat = coul if coul != "auto" else "peint_blanc"
        for sx in (-1, 1):
            for sy in (-1, 1):
                m.boite(sx * 0.2 - 0.03, sx * 0.2 + 0.03, sy * 0.17 - 0.03, sy * 0.17 + 0.03, 0, 0.2, "cypres_sombre")
        m.boite(-0.27, 0.27, -0.29, 0.23, 0.2, 0.23, mat)
        z = 0.232
        for h in (0.25, 0.25, 0.17):
            m.boite(-0.25, 0.25, -0.22, 0.22, z, z + h - 0.006, mat, var=0.2, biseau=0.006)
            for sx in (-1, 1):
                m.boite(sx * 0.255 - 0.012, sx * 0.255 + 0.012, -0.08, 0.08, z + h - 0.07, z + h - 0.045, mat)
            z += h
        m.boite(-0.14, 0.14, -0.223, -0.215, 0.232, 0.25, "sombre", biseau=0.0, var=0.0)
        m.boite(-0.29, 0.29, -0.26, 0.26, z, z + 0.06, mat, biseau=0.008)
        m.boite(-0.3, 0.3, -0.27, 0.27, z + 0.06, z + 0.075, "zinc", biseau=0.003)
    elif g == "botte_foin":
        L, W, H = 1.0, 0.5, 0.42
        secs = []
        for i in range(15):
            x = -L / 2 + L * i / 14
            creux = 0.022 if i in (3, 11) else 0.0
            secs.append([(x + m.r.uniform(-.008, .008), (W / 2 - creux) * math.copysign(abs(math.cos(a)) ** 0.35, math.cos(a)) + m.r.uniform(-.012, .012),
                          H / 2 + (H / 2 - creux) * math.copysign(abs(math.sin(a)) ** 0.35, math.sin(a)) + m.r.uniform(-.01, .01)) for a in (2 * PI * k / 24 for k in range(24))])
        m.loft(secs, "toile", biseau=0.0, var=0.1, fil=(1, 0, 0))
        for i in (3, 11):
            m.tube([V(*p) for p in secs[i]] + [V(*secs[i][0])], 0.007, "corde", 5, lisse=False)
        for _ in range(900):
            face = m.r.randrange(5)
            x, y, z = m.r.uniform(-L / 2, L / 2), m.r.uniform(-W / 2, W / 2), m.r.uniform(0.02, H)
            if face == 0:
                z = H + 0.004
            elif face in (1, 2):
                y = (W / 2 + 0.004) * (1 if face == 1 else -1)
            else:
                x = (L / 2 + 0.004) * (1 if face == 3 else -1)
            d_ = V(m.r.uniform(-1, 1), m.r.uniform(-.5, .5), m.r.uniform(-.4, .4)).normalized() * m.r.uniform(0.04, 0.12)
            p = V(x, y, z)
            q = p + d_
            q.z = max(0.004, q.z)
            m.tube([p, q], 0.0024, "toile", 3, var=0.5, lisse=False)
        m.collision(-L / 2, L / 2, -W / 2, W / 2, 0, H)
    elif g == "charrue":
        mat = "fer_rouille"
        m.tube([(-0.55, 0, 0.3), (-0.1, 0, 0.5), (0.45, 0, 0.52), (1.0, 0, 0.45)], 0.038, bois, 10)
        for s in (-1, 1):
            m.tube([(-0.25, 0, 0.12), (-0.55, s * 0.1, 0.45), (-1.05, s * 0.24, 0.85)], 0.026, bois, 8)
            m.tube([(-1.05, s * 0.24, 0.85), (-1.15, s * 0.26, 0.86)], 0.032, "cuir", 8)
        m.tube([(-0.85, -0.17, 0.66), (-0.85, 0.17, 0.66)], 0.016, bois, 8)
        m.tube([(-0.1, 0, 0.5), (-0.14, 0, 0.14)], 0.032, mat, 8)
        m.prisme([(-0.42, 0.0), (0.22, 0.0), (0.02, 0.1), (-0.3, 0.16)], -0.014, 0.014, "xz", mat, biseau=0.004)
        secs = []
        for i, x in enumerate((-0.42, -0.28, -0.14, 0.0, 0.14)):       # versoir courbe
            t = i / 4
            pr = [(x, 0.015 + (0.2 - 0.14 * t) * (k / 5) + 0.1 * (1 - t) * (k / 5) ** 2, 0.02 + (0.3 - 0.16 * t) * (k / 5)) for k in range(6)]
            secs.append(pr + [(a, b + 0.009, c) for a, b, c in reversed(pr)])
        m.loft(secs, mat, biseau=0.0, lisse=True)
        tour_(m, 0.95, 0, 0.13, [(0.095, -0.02), (0.13, -0.02), (0.13, 0.02), (0.095, 0.02)], mat, 26, axe="y")
        for k in range(4):
            a = PI * k / 4
            m.tube([(0.95 - 0.1 * math.cos(a), 0, 0.13 - 0.1 * math.sin(a)), (0.95 + 0.1 * math.cos(a), 0, 0.13 + 0.1 * math.sin(a))], 0.011, mat, 6)
        m.tube([(0.95, 0, 0.13), (0.93, 0, 0.45)], 0.016, mat, 8)
        m.tour([(0.03, -0.008), (0.047, -0.008), (0.047, 0.008), (0.03, 0.008)], 14, mat, centre=(1.05, 0, 0.45), axe="y", biseau=0.0)
        m.collision(-1.15, 1.1, -0.27, 0.27, 0, 0.6)
    elif g == "etal":                                                  # étal de marché à auvent de toile
        for sx in (-1, 1):
            for sy, h in ((-1, 1.95), (1, 2.3)):
                m.boite(sx * 0.95 - 0.035, sx * 0.95 + 0.035, sy * 0.45 - 0.035, sy * 0.45 + 0.035, 0, h, "cypres_sombre", fil=[0, 0, 1])
                m.collision(sx * 0.95 - 0.04, sx * 0.95 + 0.04, sy * 0.45 - 0.04, sy * 0.45 + 0.04, 0, h)
        for i in range(6):
            y = -0.45 + i * 0.18
            m.planche((-1.05, y, 0.85), (1.05, y, 0.85), 0.17, 0.035, bois, dehors=(0, 0, 1))
        for y in (-0.5, 0.5):
            m.boite(-1.05, 1.05, y - 0.012, y + 0.012, 0.72, 0.84, bois, fil=[1, 0, 0])
        n = 12
        for i in range(n):
            x0, x1 = -1.1 + i * 2.2 / n, -1.1 + (i + 1) * 2.2 / n
            mat = "toile_rayee" if i % 2 else "toile_blanche"
            m.loft([[(x, -0.62, 1.9), (x, -0.1, 2.07), (x, 0.55, 2.33), (x, 0.55, 2.34), (x, -0.1, 2.08), (x, -0.62, 1.91)] for x in (x0, x1)], mat, biseau=0.0)
            m.prisme([(x0, 1.9), ((x0 + x1) / 2, 1.76), (x1, 1.9)], -0.628, -0.62, "xz", mat, biseau=0.0)
        for i in range(3):                                             # cagettes de légumes
            x = -0.65 + i * 0.65
            for y0, y1 in ((-0.2, -0.185), (0.185, 0.2)):
                m.boite(x - 0.27, x + 0.27, y0, y1, 0.87, 0.99, "pin")
            for sx in (-1, 1):
                m.boite(x + sx * 0.262 - 0.008, x + sx * 0.262 + 0.008, -0.184, 0.184, 0.87, 0.99, "pin")
            mat = ("peint_rouge", "banane", "peint_ocre")[i]
            for _ in range(30):
                r_ = m.r.uniform(0.035, 0.05)
                m.pierre((x + m.r.uniform(-.2, .2), m.r.uniform(-.13, .13), 0.9 + m.r.uniform(0, .075)), (r_, r_, r_ * 0.9), mat, bosse=0.08, biseau=0.0, var=0.2)
        m.collision(-1.05, 1.05, -0.52, 0.52, 0.7, 0.9)
    else:                                                              # charrette à bras
        r = 0.45
        for sx in (-1, 1):
            d, nc = m.depuis(), len(m.colliders)
            roue_bois(m, 0.0, 0.0, r, 10, bois, 0.045)
            place(m, d, nc, T(sx * 0.5, 0, 0, rz=0 if sx > 0 else PI))
        m.tube([(-0.5, 0, r), (0.5, 0, r)], 0.028, "fer", 8)
        z = r + 0.07
        for i in range(5):
            x = -0.36 + i * 0.18
            m.planche((x, -0.65, z), (x, 0.65, z), 0.17, 0.03, bois, dehors=(0, 0, 1))
        for sx in (-1, 1):
            m.tube([(sx * 0.4, 0.7, z - 0.04), (sx * 0.4, -0.65, z - 0.04), (sx * 0.33, -1.25, z + 0.06)], 0.026, bois, 8)
            m.planche((sx * 0.43, -0.65, z + 0.14), (sx * 0.43, 0.65, z + 0.14), 0.22, 0.022, bois, dehors=(sx, 0, 0))
            m.tube([(sx * 0.36, -0.55, z - 0.06), (sx * 0.36, -0.6, 0.0)], 0.026, bois, 8)
        m.planche((-0.42, 0.66, z + 0.14), (0.42, 0.66, z + 0.14), 0.22, 0.022, bois, dehors=(0, 1, 0))
        m.tube([(-0.33, -1.25, z + 0.06), (0.33, -1.25, z + 0.06)], 0.022, bois, 8)
        m.collision(-0.55, 0.55, -0.68, 0.7, 0.1, z + 0.27)
    finir(m)


def rue_dims(v):
    return (None, None, None)


GAB_RUE = Gabarit("rue", "Objet de rue, de ferme ou de quai des années 1920 : réverbère, poteau télégraphique, borne d'incendie, boîte aux lettres, barre d'attache, abreuvoir, banc, pompe à essence, fût, bicyclette, bouée, ancre, casier à crabes, cloche, ruche, botte de foin, charrue, étal, charrette à bras",
    dict(genre=choix("reverbere", GENRES, "sorte d'objet"), bois=choix("cypres", BOIS, "parties de bois"),
         couleur=choix("auto", ["auto", "email_rouge", "email_noir", "email_vert", "email_bleu", "peint_blanc", "peint_vert", "zinc", "laiton"], "parties peintes"),
         texte=texte("", 14, "boîte aux lettres : nom ; pompe à essence : marque inventée")),
    45000, False, rue_dims, rue)


FAMILLES = [GAB_RUE]
