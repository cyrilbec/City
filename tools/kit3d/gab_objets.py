"""Gabarits des petits objets : récipients (cassables), tas, outils, poulailler, séchoirs, tombes, foyers, poteaux
indicateurs. Aucun outil tranchant qui puisse servir d'arme, aucune arme."""
import math

from gabarits import BOIS, TOITS, Gabarit, T, choix, entier, escalier, nombre, oui, place, sac, texte, partie
from gab_batiments import V, plan
from gab_ouvrages import echelle_

PI = math.pi


def bornes(m, d=0):
    """(x0, x1, y0, y1, z0, z1) des pièces créées depuis `d`."""
    P = [p for piece in m.pieces[d:] for p in piece.V]
    return tuple(f(p[i] for p in P) for i in range(3) for f in (min, max))


def poser(m):
    """Descend ou remonte tout le modèle pour que son point le plus bas soit au sol."""
    place(m, 0, 0, T(0, 0, -bornes(m)[4]))


# ------------------------------------------------------------------ récipients (cassables)
def paroi(profil, t, z0=None, z1=None):
    """Contour fermé d'une paroi d'épaisseur t à partir de son profil extérieur [(r, h)], découpé entre z0 et z1."""
    def a_h(h):
        for (r0, h0), (r1, h1) in zip(profil, profil[1:]):
            if h0 <= h <= h1 and h1 > h0:
                return (r0 + (r1 - r0) * (h - h0) / (h1 - h0), h)
    lo, hi = profil[0][1] if z0 is None else z0, profil[-1][1] if z1 is None else z1
    pts = [a_h(lo)] + [p for p in profil if lo + 1e-4 < p[1] < hi - 1e-4] + [a_h(hi)]
    return pts + [(max(0.001, r - t), h) for r, h in reversed(pts)]


def adoucir(profil, k=4):
    """Profil arrondi (Catmull-Rom) passant par les mêmes points."""
    P = [profil[0]] + list(profil) + [profil[-1]]
    res = [profil[0]]
    for a, b, c, d in zip(P, P[1:], P[2:], P[3:]):
        for i in range(1, k + 1):
            t = i / k
            r, h = (0.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t ** 3) for j in (0, 1))
            if h > res[-1][1] + 1e-4:
                res.append((max(0.002, r), min(h, profil[-1][1])))
    return res


def vase(m, profil, t, mat, n=28, secteurs=7, fond=True, centre=(0, 0, 0), groupe="corps"):
    """Récipient d'un seul tenant tant qu'il est intact, en tessons une fois cassé."""
    profil, n = adoucir(profil, 3), int(n * 1.5)
    m.tour(paroi(profil, t), n, mat, centre=centre, lisse=True, casse=False, var=0.04, biseau=0.0)
    if fond:
        m.tour([(0, profil[0][1]), (profil[0][0] - t * 0.5, profil[0][1]), (profil[0][0] - t * 0.5, profil[0][1] + t), (0, profil[0][1] + t)], n, mat, centre=centre, casse=False, var=0.04, biseau=0.0)
    h0, h1 = profil[0][1], profil[-1][1]
    zm = h0 + (h1 - h0) * m.r.uniform(0.4, 0.6)
    for k, (za, zb) in enumerate(((h0, zm), (zm, h1))):
        a = m.r.uniform(0, 1)
        for i in range(secteurs - k * 2):
            pas = 2 * PI / (secteurs - k * 2)
            m.tour(paroi(profil, t, za + 0.0005, zb - 0.0005), max(2, n // (secteurs - k * 2)), mat, centre=centre, a0=a + i * pas + 0.01, a1=a + (i + 1) * pas - 0.01, intact=False, biseau=0.0,
                   groupe=f"{groupe}_{k}_{i}", var=0.06)
    if fond:
        m.tour([(0, h0), (profil[0][0] - t * 0.6, h0), (profil[0][0] - t * 0.6, h0 + t), (0, h0 + t)], 12, mat, centre=centre, intact=False, groupe=f"{groupe}_fond", biseau=0.0)


def collision_vase(m, profil, centre=(0, 0, 0)):
    cx, cy, cz = centre
    r = max(r for r, h in profil)
    m.collision(cx - r, cx + r, cy - r, cy + r, cz + profil[0][1], cz + profil[-1][1])


def anse(m, mat, r, x0, z0, z1, groupe="anse", saillie=0.06):
    pts = [(x0 + saillie * math.sin(PI * k / 10), 0, z0 + (z1 - z0) * k / 10) for k in range(11)]
    m.tube(pts, r, mat, 8, groupe=groupe)


def assiette(m, c, R, mat, filet, groupe):
    x, y, z = c
    ext = [(R * 0.55, 0.0), (R * 0.62, 0.003), (R * 0.82, 0.012), (R, 0.022)]
    cont = [(0.001, z * 0), ] if False else None
    contour = [(0.001, 0.0)] + ext + [(R - 0.004, 0.026), (R * 0.8, 0.018), (R * 0.6, 0.009), (0.001, 0.008)]
    m.tour(contour, 30, mat, centre=c, lisse=True, casse=False, var=0.04, biseau=0.0)
    for i in range(4):
        m.tour(contour, 7, mat, centre=c, a0=i * PI / 2 + 0.03 + z * 40, a1=(i + 1) * PI / 2 - 0.03 + z * 40, intact=False, groupe=f"{groupe}_{i}", biseau=0.0, var=0.05)
    m.tour([(R * 0.9, 0.0222), (R * 0.95, 0.0235), (R * 0.95, 0.025), (R * 0.9, 0.0237)], 30, filet, centre=c, lisse=True, casse=False, biseau=0.0)


def recipient_dims(v):
    g, k = v["genre"], v["echelle"]
    d, h = dict(bouteille=(0.09, 0.3), bocal=(0.18, 0.27), pot=(0.4, 0.45), cruche=(0.3, 0.36), jarre=(0.45, 0.62), assiettes=(0.29, 0.1), tasse=(0.13, 0.085), bol=(0.2, 0.09),
                marmite=(0.42, 0.34), lanterne=(0.22, 0.4))[g]
    if g in ("cruche", "tasse"):
        return (d * 1.15 * k, d * k, h * k)
    return (d * k, d * k, h * k)


def recipient(m, v):
    g, k, mat = v["genre"], v["echelle"], v["matiere"]
    auto = dict(bouteille="verre_ambre", bocal="verre", pot="terre_cuite", cruche="gres", jarre="gres", assiettes="faience", tasse="faience", bol="faience", marmite="fer", lanterne="fer_rouille")
    mat = auto[g] if mat == "auto" else mat
    debut, nc = m.depuis(), len(m.colliders)
    if g == "bouteille":
        pr = [(0.04, 0.0), (0.044, 0.012), (0.044, 0.175), (0.038, 0.2), (0.018, 0.232), (0.015, 0.275), (0.018, 0.278), (0.018, 0.29)]
        vase(m, pr, 0.004, mat, 20, 5)
        m.tour([(0, 0.278), (0.0135, 0.278), (0.0135, 0.3), (0, 0.3)], 12, "pin", groupe="bouchon", lisse=True)
        if v["contenu"]:
            m.tour([(0.0445, 0.07), (0.0453, 0.07), (0.0453, 0.14), (0.0445, 0.14)], 20, "toile_blanche", casse=False, lisse=True, biseau=0.0)
        collision_vase(m, pr)
    elif g == "bocal":
        pr = [(0.078, 0.0), (0.09, 0.018), (0.09, 0.19), (0.082, 0.215), (0.062, 0.23), (0.062, 0.25)]
        vase(m, pr, 0.005, mat, 28, 6)
        m.tour([(0, 0.245), (0.067, 0.245), (0.067, 0.268), (0.05, 0.272), (0, 0.272)], 28, "zinc", groupe="couvercle", lisse=True)
        if v["contenu"]:
            c = m.r.choice(("banane", "peint_ocre", "email_rouge"))
            for i in range(44):
                a, rr = m.r.uniform(0, 6.3), m.r.uniform(0, 0.062)
                z = 0.022 + i / 44 * 0.13
                m.pierre((rr * math.cos(a), rr * math.sin(a), z), (0.02, 0.02, 0.016), c, cap=a, groupe=f"contenu{i % 5}", var=0.25, biseau=0.0)
        collision_vase(m, pr)
    elif g in ("pot", "jarre", "cruche"):
        if g == "pot":
            pr = [(0.13, 0.0), (0.165, 0.09), (0.19, 0.24), (0.185, 0.37), (0.165, 0.405), (0.19, 0.425), (0.2, 0.45)]
            vase(m, pr, 0.014, mat, 30, 7)
        elif g == "jarre":
            pr = [(0.14, 0.0), (0.2, 0.1), (0.225, 0.28), (0.21, 0.42), (0.13, 0.53), (0.105, 0.56), (0.13, 0.6), (0.135, 0.62)]
            vase(m, pr, 0.016, mat, 30, 7)
            for sx in (-1, 1):
                d = m.depuis()
                anse(m, mat, 0.018, 0.155, 0.43, 0.55, f"anse{sx}", 0.06)
                if sx < 0:
                    m.transforme(d, T(rz=PI))
        else:
            pr = [(0.09, 0.0), (0.135, 0.07), (0.15, 0.17), (0.12, 0.26), (0.062, 0.3), (0.058, 0.33), (0.072, 0.36)]
            vase(m, pr, 0.01, mat, 26, 6)
            anse(m, mat, 0.016, 0.064, 0.17, 0.33, "anse", 0.11)
        collision_vase(m, pr)
    elif g == "assiettes":
        for i in range(v["nombre"]):
            assiette(m, (m.r.uniform(-0.006, 0.006), m.r.uniform(-0.006, 0.006), i * 0.0125), 0.14, mat, "faience_bleue", f"assiette{i}")
        m.collision(-0.138, 0.138, -0.138, 0.138, 0, 0.0135 + v["nombre"] * 0.0125)
    elif g in ("tasse", "bol"):
        if g == "tasse":
            pr = [(0.026, 0.0), (0.038, 0.012), (0.044, 0.05), (0.047, 0.085)]
            assiette(m, (0, 0, 0), 0.075, mat, "faience_bleue", "soucoupe")
            d = m.depuis()
            vase(m, pr, 0.004, mat, 24, 5, groupe="tasse")
            anse(m, mat, 0.006, 0.042, 0.022, 0.07, "anse", 0.028)
            m.transforme(d, T(0, 0, 0.009))
        else:
            pr = [(0.045, 0.0), (0.075, 0.022), (0.095, 0.055), (0.1, 0.09)]
            vase(m, pr, 0.007, mat, 30, 7)
            m.tour([(0.097, 0.07), (0.1015, 0.07), (0.103, 0.08), (0.0985, 0.08)], 30, "faience_bleue", casse=False, lisse=True, biseau=0.0)
        collision_vase(m, pr)
    elif g == "marmite":
        pr = [(0.1, 0.06), (0.17, 0.1), (0.2, 0.18), (0.19, 0.27), (0.175, 0.3), (0.192, 0.32)]
        vase(m, pr, 0.012, mat, 30, 6)
        for i in range(3):
            a = 2 * PI * i / 3 + 0.5
            m.tube([(0.11 * math.cos(a), 0.11 * math.sin(a), 0.085), (0.14 * math.cos(a), 0.14 * math.sin(a), 0.0)], 0.018, mat, 8, r1=0.012, groupe=f"pied{i}")
        m.tube([(-0.19, 0, 0.29), (-0.13, 0, 0.40), (0, 0, 0.44), (0.13, 0, 0.40), (0.19, 0, 0.29)], 0.008, "fer", 6, groupe="anse")
        collision_vase(m, [(0.2, 0.0), (0.2, 0.32)])
    else:                                                             # lanterne tempête
        m.tour([(0, 0), (0.095, 0), (0.1, 0.012), (0.1, 0.06), (0.07, 0.08), (0.03, 0.085), (0, 0.085)], 36, mat, lisse=True, groupe="reservoir")
        m.tour([(0, 0.085), (0.034, 0.085), (0.034, 0.11), (0, 0.11)], 14, "laiton", lisse=True, groupe="bec")
        d_ = m.depuis()                                                # molette de la mèche
        m.tube([(0, -0.03, 0.098), (0, -0.112, 0.098)], 0.004, "laiton", 8, groupe="molette")
        m.tour([(0.004, -0.004), (0.02, -0.004), (0.022, 0.0), (0.02, 0.004), (0.004, 0.004)], 18, "laiton", centre=(0, -0.114, 0.098), axe="y", lisse=True, groupe="molette", biseau=0.0)
        partie(m, d_, "molette")
        m.tour([(0, 0.0), (0.017, 0.0), (0.017, 0.012), (0.012, 0.016), (0, 0.016)], 16, "laiton", centre=(0.055, 0.045, 0.072), lisse=True, groupe="bouchon", biseau=0.0)
        m.tube([(-0.016, 0.0, 0.105), (-0.012, 0.0, 0.14)], 0.003, "toile", 6, groupe="meche")
        pr = [(0.036, 0.11), (0.066, 0.15), (0.07, 0.19), (0.052, 0.24), (0.04, 0.265)]
        d_ = m.depuis()
        vase(m, pr, 0.003, "verre", 22, 5, fond=False, groupe="globe")
        m.tour([(0.032, 0.108), (0.044, 0.108), (0.044, 0.116), (0.032, 0.116)], 22, mat, lisse=True, groupe="globe", biseau=0.0)
        partie(m, d_, "globe")
        m.tour([(0, 0.262), (0.055, 0.262), (0.062, 0.278), (0.028, 0.3), (0.028, 0.32), (0.045, 0.325), (0, 0.345)], 30, mat, lisse=True, groupe="chapeau")
        m.tour([(0.0285, 0.299), (0.0305, 0.301), (0.0305, 0.319), (0.0285, 0.321)], 30, "charbon", lisse=True, groupe="chapeau", biseau=0.0)   # noir de fumée
        for k_ in range(8):                                            # trous d'aération du chapeau
            a_ = 2 * PI * k_ / 8
            m.rivet((0.0305 * math.cos(a_), 0.0305 * math.sin(a_), 0.31), (math.cos(a_), math.sin(a_), 0), "charbon", 0.0046)
        m.tube([(-0.012, 0.0, 0.14), (-0.0112, 0.0, 0.1475)], 0.0036, "charbon", 6, groupe="meche")   # bout de mèche noirci
        for sx in (-1, 1):                                             # tubes d'air latéraux, coudes doux
            m.tube([(sx * x_, 0, z_) for x_, z_ in ((0.082, 0.052), (0.094, 0.066), (0.101, 0.09), (0.103, 0.12), (0.103, 0.23), (0.1, 0.262), (0.09, 0.288), (0.074, 0.303), (0.052, 0.31), (0.03, 0.31))],
                   0.0085, mat, 10, groupe=f"cage{sx}")
        for z_, r_ in ((0.148, 0.083), (0.222, 0.079)):                 # anneaux de garde autour du verre
            m.tube([(r_ * math.cos(2 * PI * k / 32), r_ * math.sin(2 * PI * k / 32), z_) for k in range(33)], 0.0024, "fer", 6, groupe="cage-1")
        for j_ in range(4):
            a_ = PI / 4 + PI / 2 * j_
            m.tube([(r_ * math.cos(a_), r_ * math.sin(a_), z_) for r_, z_ in ((0.048, 0.113), (0.083, 0.148), (0.079, 0.222), (0.05, 0.262))], 0.0022, "fer", 6, groupe="cage1")
        for z_ in (0.014, 0.058):                                       # coutures embouties du réservoir
            m.tour([(0.0995, -0.004), (0.103, -0.0015), (0.103, 0.0015), (0.0995, 0.004)], 28, mat, centre=(0, 0, z_), lisse=True, groupe="reservoir", biseau=0.0)
        m.boite(-0.028, 0.028, -0.1035, -0.098, 0.024, 0.048, "laiton", groupe="reservoir", biseau=0.001)
        d_ = m.depuis()
        m.tube([(-0.108, 0, 0.245), (-0.104, 0, 0.30), (-0.078, 0, 0.365), (-0.035, 0, 0.395), (0, 0, 0.402), (0.035, 0, 0.395), (0.078, 0, 0.365), (0.104, 0, 0.30), (0.108, 0, 0.245)], 0.004, "fer", 8, groupe="anse")
        m.tour([(0.0045, -0.028), (0.0095, -0.025), (0.0105, 0.0), (0.0095, 0.025), (0.0045, 0.028)], 12, "chene", centre=(0, 0, 0.402), axe="x", lisse=True, groupe="anse", biseau=0.0)
        partie(m, d_, "anse")
        m.collision(-0.1, 0.1, -0.1, 0.1, 0, 0.35)
    if k != 1.0:
        from mathutils import Matrix
        place(m, debut, nc, Matrix.Scale(k, 4))


GAB_RECIPIENT = Gabarit("recipient", "Récipient ou petit objet de ménage (cassable) : bouteille, bocal, pot, cruche, jarre, assiettes, tasse, bol, marmite, lanterne",
    dict(genre=choix("pot", ["bouteille", "bocal", "pot", "cruche", "jarre", "assiettes", "tasse", "bol", "marmite", "lanterne"], "sorte d'objet"),
         matiere=choix("auto", ["auto", "verre", "verre_vert", "verre_ambre", "terre_cuite", "gres", "faience", "faience_bleue", "fer", "fer_rouille", "zinc", "laiton"],
                       "matière (auto : celle qui convient au genre)"),
         echelle=nombre(1.0, 0.6, 1.6, "taille relative"), contenu=oui(True, "bocal : conserves ; bouteille : étiquette"), nombre=entier(6, 4, 14, "assiettes : nombre dans la pile")),
    12000, True, recipient_dims, recipient)


# ------------------------------------------------------------------ tas, piles, chargements
def tas_dims(v):
    if v["genre"] == "cairn":
        return (v["hauteur"] * 0.75, v["hauteur"] * 0.75, v["hauteur"])
    if v["genre"] == "sacs":
        return (v["longueur"] + 0.2, None, None)
    if v["genre"] == "bananes":
        return (v["longueur"] * 0.85, None, None)
    return (v["longueur"] + 0.25, None, v["hauteur"])


def bille(m, c, r, lg, fendue):
    """Bûche couchée selon y : ronde ou en quartier."""
    x, y, z = c
    a0 = m.r.uniform(0, 6.3)
    if fendue:
        pts = [(x, z)] + [(x + 1.55 * r * math.cos(a0 + k * PI / 6), z + 1.55 * r * math.sin(a0 + k * PI / 6)) for k in range(4)]
        dx, dz = -0.8 * r * math.cos(a0 + PI / 4), -0.8 * r * math.sin(a0 + PI / 4)
        pts = [(a + dx, b + dz) for a, b in pts]
    else:
        pts = [(x + r * m.r.uniform(.9, 1.08) * math.cos(a0 + 2 * PI * k / 9), z + r * m.r.uniform(.9, 1.08) * math.sin(a0 + 2 * PI * k / 9)) for k in range(9)]
    d = y - lg / 2 + m.r.uniform(-0.03, 0.03)
    m.prisme(pts, d, d + lg, "xz", "cypres_sombre", fil=(0, 1, 0), var=0.25, biseau=0.006)
    for yy, s in ((d, -1), (d + lg, 1)):                              # bois de bout clair
        cx, cz = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        m.prisme([(cx + (a - cx) * 0.86, cz + (b - cz) * 0.86) for a, b in pts], yy + s * 0.0005, yy + s * 0.006, "xz", "pin", fil=(1, 0, 0), var=0.2, biseau=0.0)


def tas(m, v):
    tas_(m, v)
    poser(m)


def tas_(m, v):
    g, L, H = v["genre"], v["longueur"], v["hauteur"]
    hx = L / 2
    if g == "bois":
        r, z, rang = 0.075, 0.0, 0
        while z + r * 1.6 < H:
            x = -hx + r + (r if rang % 2 else 0)
            while x < hx - r:
                rr = r * m.r.uniform(0.85, 1.1)
                bille(m, (x + m.r.uniform(-.008, .008), 0, z + rr), rr, 0.85, m.r.random() < 0.6)
                x += 2 * r * 1.02
            z += r * 1.78
            rang += 1
        for sx in (-1, 1):
            for y in (-0.28, 0.28):
                m.tube([(sx * (hx + 0.05), y, 0), (sx * (hx + 0.07), y, H + 0.12)], 0.045, "cypres_sombre", 8)
        for y in (-0.62, 0.66, 0.58):
            x = m.r.uniform(-hx * 0.7, hx * 0.7)
            d = m.depuis()
            bille(m, (0, 0, 0.07), 0.07, 0.6, True)
            m.transforme(d, T(x, y, 0.0, rz=m.r.uniform(1.0, 2.2)))
        m.collision(-hx, hx, -0.45, 0.45, 0, H)
    elif g == "planches":
        ep, z = 0.045, 0.0
        for x in (-hx * 0.75, 0, hx * 0.75):
            m.boite(x - 0.06, x + 0.06, -0.55, 0.55, 0, 0.1, "cypres_sombre")
        z = 0.1
        while z + ep < H:
            y = -0.5
            while y < 0.42:
                lg = m.r.uniform(0.14, 0.24)
                lg = min(lg, 0.5 - y)
                dx = m.r.uniform(-0.08, 0.08)
                m.planche((-hx + dx, y + lg / 2, z + ep / 2), (hx + dx - m.r.uniform(0, .1), y + lg / 2, z + ep / 2), lg - 0.012, ep - 0.004, "pin", dehors=(0, 0, 1), var=0.25)
                y += lg
            z += ep
            if z + 0.035 < H:
                for x in (-hx * 0.75, 0, hx * 0.75):
                    m.boite(x - 0.03, x + 0.03, -0.54, 0.54, z, z + 0.022, "cypres")
                z += 0.022
        m.collision(-hx, hx, -0.55, 0.55, 0, H)
    elif g in ("charbon", "ferraille"):
        larg = L * 0.55
        if g == "charbon":
            m.tour([(0, 0), (1.0, 0), (0.55, 0.55), (0.18, 0.86), (0, 0.9)], 22, "charbon", centre=(0, 0, 0), var=0.05)
            d = m.depuis() - 1
            from mathutils import Matrix
            m.transforme(d, Matrix.Diagonal((hx * 0.82, larg / 2 * 0.82, H, 1)))
            for i in range(int(L * larg * 80)):
                a, t = m.r.uniform(0, 6.3), m.r.random() ** 0.6
                rr = m.r.uniform(0.03, 0.09)
                z = H * 0.93 * (1 - t ** 1.25) * m.r.uniform(0.86, 1.0)
                m.pierre((hx * t * math.cos(a) * 0.96, larg / 2 * t * math.sin(a) * 0.96, max(rr * 0.75, z)), (rr, rr * 0.8, rr * 0.7), "charbon", cap=a, var=0.4, bosse=0.3, biseau=0.0)
            for sx in (-0.4, 0.5):                                     # pelletées de boulets épars
                for i in range(20):
                    rr = m.r.uniform(0.02, 0.05)
                    m.pierre((sx * L + m.r.uniform(-.25, .25), -larg / 2 - m.r.uniform(-0.05, .2), rr * 0.75), (rr, rr, rr * 0.7), "charbon", cap=m.r.uniform(0, 3), var=0.4, biseau=0.0)
        else:
            def jeter(fabrique, n):
                for i in range(n):
                    a, t = m.r.uniform(0, 6.3), m.r.random() ** 0.7
                    x, y = hx * t * math.cos(a) * 0.72, larg / 2 * t * math.sin(a) * 0.72
                    z = H * 0.75 * (1 - t ** 1.3) * m.r.uniform(0.2, 1.0)
                    d = m.depuis()
                    fabrique()
                    m.transforme(d, T(x, y, z, rz=m.r.uniform(0, 6.3), rx=m.r.uniform(-0.55, 0.55)))
                    bas = min(p.z for piece in m.pieces[d:] for p in piece.V)
                    if bas < 0:
                        m.transforme(d, T(0, 0, -bas))
            jeter(lambda: m.tour([(r0 := m.r.uniform(0.2, 0.42), -0.03), (r0 + 0.035, -0.03), (r0 + 0.035, 0.03), (r0, 0.03)], 20, "fer_rouille", lisse=True), int(L * 2.2))
            jeter(lambda: m.tube([(-0.5, 0, 0), (-0.15, 0, 0.0), (0.05, m.r.uniform(.05, .25), 0.0), (0.4, 0.35, m.r.uniform(-.1, .1))], 0.035, "fer_rouille", 8), int(L * 4))
            jeter(lambda: m.boite(-0.35, 0.35, -0.22, 0.22, -0.006, 0.006, "tole_rouillee"), int(L * 3.5))
            jeter(lambda: m.tour([(0, -0.14), (0.14, -0.14), (0.15, 0.14), (0.135, 0.14), (0.125, -0.12), (0, -0.12)], 16, "zinc", lisse=True), int(L * 1.5))
            jeter(lambda: m.tube([(0.09 * math.cos(k * 0.8), 0.09 * math.sin(k * 0.8), k * 0.016 - 0.2) for k in range(26)], 0.012, "fer", 6), int(L * 1.2))
            jeter(lambda: m.boite(-0.45, 0.45, -0.035, 0.035, -0.02, 0.02, "fer"), int(L * 3))
            jeter(lambda: m.tube([(0.07 * math.cos(k * PI / 5), 0.04 * math.sin(k * PI / 5), 0) for k in range(10)], 0.012, "fer_rouille", 6), int(L * 4))
        x0, x1, y0, y1, z0, z1 = bornes(m)
        m.collision_points([(x0 * 0.85, 0, z0), (x1 * 0.85, 0, z0), (0, y0 * 0.85, z0), (0, y1 * 0.85, z0), (0, 0, z1 * 0.9)])
    elif g == "sacs":
        pas = 0.66
        n = max(1, int(round(L / pas)))
        niveaux = max(1, int(round(H / 0.22)))
        for k in range(niveaux):
            nn = n - (1 if k and n > 1 and k % 2 else 0) - max(0, k - 2)
            for i in range(max(1, nn)):
                x = -max(1, nn) * pas / 2 + (i + 0.5) * pas
                for j, y in enumerate((-0.2, 0.2) if L > 1.0 and k < niveaux - 1 else (0.0,)):
                    sac(m, x + m.r.uniform(-.03, .03), y + m.r.uniform(-.03, .03), k * 0.175, PI / 2 + m.r.uniform(-0.12, 0.12) + (PI if m.r.random() < 0.5 else 0), f"sac{k}_{i}_{j}")
        x0, x1, y0, y1, z0, z1 = bornes(m)
        m.collision(x0 + 0.03, x1 - 0.03, y0 + 0.02, y1 - 0.02, max(0, z0), z1 - 0.02)
    elif g == "coton":
        bl, bw, bh = 1.4, 0.66, 0.6
        n = max(1, int(round(L / (bw + 0.04))))
        niveaux = max(1, int(round(H / bh)))
        for k in range(niveaux):
            nn = max(1, n - k)
            for i in range(nn):
                x = -nn * (bw + 0.04) / 2 + (i + 0.5) * (bw + 0.04)
                d, nc = m.depuis(), len(m.colliders)
                secs = []
                for j in range(17):
                    y = -bl / 2 + bl * j / 16
                    creux = 0.035 if j % 4 == 2 else 0.0              # cercles qui serrent la balle
                    bout = 0.06 if j in (0, 16) else 0.0
                    a, b = bw / 2 - creux - bout, bh / 2 - creux - bout
                    secs.append([(a * math.copysign(abs(math.cos(q)) ** 0.45, math.cos(q)) + m.r.uniform(-.006, .006), y, bh / 2 + b * math.copysign(abs(math.sin(q)) ** 0.45, math.sin(q)) + m.r.uniform(-.006, .006))
                                 for q in (2 * PI * s / 20 for s in range(20))])
                m.loft(secs, "toile", lisse=True, biseau=0.0, var=0.12)
                for j in (2, 6, 10, 14):
                    m.tube([V(*p) for p in secs[j]] + [V(*secs[j][0])], 0.009, "fer_rouille", 6, lisse=False)
                for sy in (-1, 1):                                    # coton qui perce aux bouts
                    cx, cz = m.r.uniform(-.15, .15), m.r.uniform(.2, .42)
                    for _ in range(9):
                        r_ = m.r.uniform(.014, .034)
                        m.pierre((cx + m.r.gauss(0, .045), sy * (bl / 2 - 0.004), cz + m.r.gauss(0, .03)), (r_, r_ * 0.55, r_ * 0.8), "toile_blanche", cap=m.r.uniform(-.4, .4), bosse=0.4, biseau=0.0)
                m.collision(-bw / 2, bw / 2, -bl / 2, bl / 2, 0, bh)
                place(m, d, nc, T(x, m.r.uniform(-.05, .05), k * (bh - 0.012), rz=m.r.uniform(-0.05, 0.05)))
    elif g == "bananes":
        n = max(2, int(L / 0.42))
        for i in range(n):
            d, nc = m.depuis(), len(m.colliders)
            m.tube([(-0.3, 0, 0.06), (0.34, 0, 0.07)], 0.028, "banane", 8, var=0.2)
            for k in range(8):
                x = -0.22 + k * 0.065
                for j in range(9):
                    a = -0.45 + j * 0.48 + (k % 2) * 0.24
                    u = V(0, math.cos(a), math.sin(a))
                    p0 = V(x, 0, 0.065) + u * 0.045
                    p1 = V(x + 0.035, 0, 0.065) + u * 0.11
                    p2 = V(x + 0.1, 0, 0.065) + u * 0.125
                    if p2.z > 0.0 and p1.z > 0.0:
                        m.tube([p0, p1, p2], 0.019, "banane", 6, r1=0.008, var=0.22)
            x0, x1, y0, y1, z0, z1 = bornes(m, d)
            m.collision(x0 + 0.02, x1 - 0.02, y0 + 0.02, y1 - 0.02, max(0, z0), z1 - 0.02)
            place(m, d, nc, T(-hx + 0.3 + i * (L - 0.6) / max(1, n - 1), m.r.uniform(-.12, .12), 0, rz=PI / 2 + m.r.uniform(-0.25, 0.25)))
    elif g == "paille":                                               # meule basse de paille ou de bagasse
        from gabarits import paille
        secs = []
        for i in range(9):
            t = -1 + 2 * i / 8
            w, h = hx * 0.55 * (1 - 0.75 * t * t), H * (1 - 0.8 * t * t)
            secs.append([(t * hx * 0.9 + m.r.uniform(-.03, .03), w * math.cos(a) + m.r.uniform(-.03, .03), max(0.0, h * math.sin(a) + (m.r.uniform(-.04, .02) if 0 < a < PI else 0))) for a in (PI * k / 12 for k in range(13))])
        m.loft(secs, "toile", biseau=0.0, var=0.25, fil=(1, 0, 0))
        for _ in range(2200):
            t, a = m.r.uniform(-1, 1), m.r.uniform(0, PI)
            w, h = hx * 0.55 * (1 - 0.75 * t * t), H * (1 - 0.8 * t * t)
            p = V(t * hx * 0.9, w * math.cos(a), h * math.sin(a))
            q = p + V(m.r.uniform(-.5, .5), m.r.uniform(-1, 1), m.r.uniform(-.7, .5)).normalized() * m.r.uniform(0.08, 0.2)
            q.z = max(0.004, q.z)
            m.tube([p, q], 0.003, "toile", 3, var=0.5, lisse=False, casse=False)
        paille(m, -hx, hx, -hx * 0.65, hx * 0.65, 0.004, 320)
        m.collision(-hx * 0.8, hx * 0.8, -hx * 0.4, hx * 0.4, 0, H * 0.7)
    else:                                                             # cairn
        z, r = 0.0, H * 0.32
        while z < H * 0.93:
            h = max(0.035, r * m.r.uniform(0.34, 0.5))
            h = min(h, (H - z) / 1.7)
            if h < 0.025:
                break
            m.pierre((m.r.uniform(-r, r) * 0.12, m.r.uniform(-r, r) * 0.12, z + h * 0.86), (r * m.r.uniform(.9, 1.15), r * m.r.uniform(.8, 1.0), h), "pierre", cap=m.r.uniform(0, 3), var=0.3, bosse=0.22, biseau=0.0)
            z += h * 1.62
            r *= 0.84
        for _ in range(9):
            a, rr = m.r.uniform(0, 6.3), H * m.r.uniform(.035, .09)
            m.pierre((H * 0.33 * math.cos(a), H * 0.33 * math.sin(a), rr * 0.7), (rr, rr * .9, rr * .75), "pierre", cap=a, var=0.3, biseau=0.0)
        m.collision(-H * 0.25, H * 0.25, -H * 0.25, H * 0.25, 0, H * 0.9)


GAB_TAS = Gabarit("tas", "Tas, pile ou chargement : bois de chauffage, planches, charbon, ferraille, sacs, balles de coton, régimes de bananes, paille, cairn",
    dict(genre=choix("bois", ["bois", "planches", "charbon", "ferraille", "sacs", "coton", "bananes", "paille", "cairn"], "sorte de tas"),
         longueur=nombre(2.4, 0.6, 5.0, "en m (cairn : sans effet)"), hauteur=nombre(1.0, 0.3, 2.2, "en m")),
    60000, False, tas_dims, tas, hauteur_libre=True)


# ------------------------------------------------------------------ outils
OUTILS = ["pelle", "pioche", "rateau", "houe", "fourche", "marteau", "scie", "enclume", "brouette", "echelle", "baquet", "seau"]


def outil_dims(v):
    return {"enclume": (0.75, None, 0.75), "brouette": (1.55, 0.68, 0.7), "echelle": (v["longueur"] + 0.05, 0.55, None), "baquet": (0.72, 0.72, None), "seau": (0.3, 0.3, 0.42),
            "marteau": (0.36, None, None), "scie": (0.85, None, None)}.get(v["genre"], (v["longueur"] + 0.1, None, None))


def outil(m, v):
    from gabarits import seau
    g, L, fer = v["genre"], v["longueur"], v["metal"]
    hx = L / 2

    def manche(x0, x1, z=0.03, r=0.018):
        m.tube([(x0, 0, z), (x0 + (x1 - x0) * 0.5, 0.004, z), (x1, 0, z)], r, "pin", 10)

    def douille(x0, x1, z, r=0.026):
        m.tube([(x0, 0, z), (x1, 0, z)], r, fer, 10, r1=r * 0.85)

    if g in ("pelle", "fourche"):
        z = 0.035
        manche(-hx, hx - 0.33, z)
        douille(hx - 0.36, hx - 0.26, z)
        if g == "pelle":
            secs = []
            for x, w, cr in ((hx - 0.28, 0.025, 0.0), (hx - 0.24, 0.1, 0.025), (hx - 0.1, 0.105, 0.03), (hx - 0.02, 0.085, 0.022), (hx, 0.04, 0.008)):
                pr = [(x, -w + 2 * w * k / 6, 0.006 + cr * (abs(k - 3) / 3) ** 2) for k in range(7)]
                secs.append(pr + [(a, b, c + 0.005) for a, b, c in reversed(pr)])
            m.loft(secs, fer, lisse=True, biseau=0.0)
            for s in (-1, 1):                                          # poignée en D
                m.tube([(-hx + 0.01, 0, z), (-hx - 0.08, s * 0.065, z)], 0.014, "pin", 8)
            m.tube([(-hx - 0.08, -0.07, z), (-hx - 0.08, 0.07, z)], 0.016, "pin", 8)
        else:
            m.tube([(hx - 0.27, -0.11, z), (hx - 0.25, 0, z), (hx - 0.27, 0.11, z)], 0.014, fer, 8)
            for y in (-0.11, -0.037, 0.037, 0.11):
                m.tube([(hx - 0.27, y, z), (hx - 0.15, y * 1.05, z - 0.005), (hx, y * 1.05, 0.02)], 0.009, fer, 8, r1=0.003)
    elif g == "pioche":
        z = 0.035
        manche(-hx, hx - 0.02, z, 0.021)
        douille(hx - 0.08, hx, z, 0.036)
        m.tube([(hx - 0.1, -0.29, z - 0.012), (hx - 0.04, -0.17, z + 0.008), (hx - 0.03, 0, z)], 0.008, fer, 10, r1=0.026)
        m.tube([(hx - 0.04, 0, z), (hx - 0.05, 0.16, z + 0.006)], 0.022, fer, 10, r1=0.018)
        m.prisme([(hx - 0.075, 0.14), (hx - 0.025, 0.14), (hx - 0.04, 0.29), (hx - 0.11, 0.29)], z - 0.006, z + 0.006, "xy", fer, fil=(0, 1, 0))
    elif g in ("rateau", "houe"):
        z = 0.03
        manche(-hx, hx - 0.06, z)
        douille(hx - 0.12, hx - 0.02, z)
        if g == "rateau":
            m.boite(hx - 0.04, hx - 0.01, -0.2, 0.2, z - 0.012, z + 0.012, fer)
            for i in range(11):
                y = -0.19 + i * 0.038
                m.tube([(hx - 0.022, y, z), (hx + 0.0, y, z + 0.075)], 0.006, fer, 6, r1=0.002)
        else:
            m.tube([(hx - 0.04, 0, z), (hx - 0.0, 0, z + 0.05)], 0.02, fer, 8)
            m.prisme([(-0.05, z + 0.02), (0.05, z + 0.02), (0.085, z + 0.16), (-0.085, z + 0.16)], hx - 0.012, hx - 0.002, "yz", fer, fil=(0, 0, 1))
    elif g == "marteau":
        manche(-0.17, 0.13, 0.025, 0.017)
        m.boite(0.1, 0.15, -0.075, 0.05, 0.0, 0.05, fer, biseau=0.01)
        m.prisme([(0.105, 0.05), (0.145, 0.05), (0.13, 0.1), (0.12, 0.1)], 0.016, 0.034, "xy", fer, fil=(0, 1, 0))
    elif g == "scie":
        m.prisme([(-0.17, 0.0), (0.41, 0.0), (0.41, 0.075), (-0.17, 0.15)], 0.014, 0.017, "xy", fer, fil=(1, 0, 0), biseau=0.0)
        for i in range(40):                                            # denture
            x = -0.17 + i * 0.0145
            m.prisme([(x, 0.0005), (x + 0.0072, -0.012), (x + 0.0145, 0.0005)], 0.0143, 0.0167, "xy", fer, fil=(1, 0, 0), biseau=0.0)
        m.prisme([(-0.3, -0.01), (-0.16, -0.005), (-0.15, 0.15), (-0.24, 0.17), (-0.31, 0.1)], 0.0, 0.03, "xy", "cypres", biseau=0.008)
        m.prisme([(-0.27, 0.035), (-0.21, 0.035), (-0.205, 0.11), (-0.265, 0.115)], 0.0301, 0.0305, "xy", "sombre", biseau=0.0)
    elif g == "enclume":
        m.tour([(0, 0), (0.21, 0), (0.19, 0.42), (0, 0.42)], 18, "cypres_sombre", var=0.2)
        for z in (0.06, 0.34):
            m.tour([(0.2, 0), (0.214, 0), (0.212, 0.04), (0.198, 0.04)], 22, "fer_rouille", centre=(0, 0, z), lisse=True)
        m.prisme([(-0.16, 0.42), (0.16, 0.42), (0.14, 0.46), (0.07, 0.5), (0.07, 0.56), (0.2, 0.6), (0.2, 0.68), (-0.2, 0.68), (-0.2, 0.62), (-0.07, 0.56), (-0.07, 0.5), (-0.14, 0.46)], -0.07, 0.07, "xz", "fer", fil=(1, 0, 0), biseau=0.01)
        m.tube([(0.18, 0, 0.645), (0.4, 0, 0.66)], 0.038, "fer", 12, r1=0.006)
        m.collision(-0.22, 0.4, -0.22, 0.22, 0, 0.68)
    elif g == "brouette":
        bois = "cypres"
        m.tour([(0.15, -0.035), (0.2, -0.035), (0.2, 0.035), (0.15, 0.035)], 24, bois, centre=(0.55, 0, 0.2), axe="y", lisse=True)
        for k in range(6):
            a = PI * k / 3
            m.tube([(0.55, 0, 0.2), (0.55 + 0.16 * math.cos(a), 0, 0.2 + 0.16 * math.sin(a))], 0.018, bois, 6)
        m.tube([(0.55, -0.2, 0.2), (0.55, 0.2, 0.2)], 0.022, "fer", 10)
        for sy in (-1, 1):
            m.tube([(0.57, sy * 0.13, 0.2), (0.0, sy * 0.22, 0.33), (-0.92, sy * 0.3, 0.5)], 0.028, bois, 8)
            m.tube([(-0.38, sy * 0.25, 0.39), (-0.42, sy * 0.3, 0.0)], 0.028, bois, 8)
            m.prisme([(-0.42, 0.39), (0.3, 0.33), (0.52, 0.66), (-0.55, 0.68)], sy * 0.3 - 0.014, sy * 0.3 + 0.014, "xz", bois, fil=(1, 0, 0))
        for i in range(5):
            y = -0.22 + i * 0.11
            m.planche((-0.42, y, 0.4), (0.31, y, 0.345), 0.105, 0.025, bois, dehors=(0, 0, 1))
        m.planche((0.31, -0.29, 0.34), (0.31, 0.29, 0.34), 0.03, 0.03, bois, dehors=(0, 0, 1))
        for x0, z0_, x1, z1_ in ((0.31, 0.36, 0.52, 0.66), (-0.42, 0.42, -0.54, 0.67)):
            for k in range(2):
                f0, f1 = k / 2, (k + 0.94) / 2
                m.planche((x0 + (x1 - x0) * (f0 + f1) / 2, -0.28, z0_ + (z1_ - z0_) * (f0 + f1) / 2), (x0 + (x1 - x0) * (f0 + f1) / 2, 0.28, z0_ + (z1_ - z0_) * (f0 + f1) / 2), 0.15, 0.022, bois, dehors=(1 if x1 > 0 else -1, 0, 0.3))
        m.collision(-0.55, 0.6, -0.31, 0.31, 0, 0.68)
    elif g == "echelle":
        d, nc = m.depuis(), len(m.colliders)
        for sy in (-1, 1):
            m.boite(-hx, hx, sy * 0.23 - 0.022, sy * 0.23 + 0.022, 0.0, 0.07, "pin", fil=[1, 0, 0])
        for i in range(int((L - 0.2) / 0.28) + 1):
            x = -hx + 0.14 + i * 0.28
            m.tube([(x, -0.235, 0.035), (x, 0.235, 0.035)], 0.017, "pin", 8)
        m.collision(-hx, hx, -0.26, 0.26, 0, 0.07)
    elif g == "baquet":
        for k in range(20):
            a = 2 * PI * k / 20
            haut = 0.44 if k % 10 == 0 else 0.36
            m.tour([(0.28, 0), (0.34, haut), (0.318, haut), (0.262, 0)], 2, "cypres", a0=a + 0.005, a1=a + 2 * PI / 20 - 0.005, var=0.25, biseau=0.002)
        m.tour([(0, 0.03), (0.272, 0.03), (0.272, 0.055), (0, 0.055)], 30, "cypres_sombre")
        for z in (0.05, 0.27):
            a_, b_ = 0.28 + 0.06 * z / 0.36, 0.28 + 0.06 * (z + 0.03) / 0.36
            m.tour([(a_ + 0.001, z), (b_ + 0.001, z + 0.03), (b_ + 0.006, z + 0.03), (a_ + 0.006, z)], 40, "fer_rouille", lisse=True)
        d = m.depuis()                                                 # planche à laver appuyée au bord
        for sx in (-1, 1):
            m.boite(sx * 0.12 - 0.018, sx * 0.12 + 0.018, -0.012, 0.012, 0, 0.55, "pin", fil=[0, 0, 1])
        m.boite(-0.102, 0.102, -0.01, 0.012, 0.46, 0.53, "pin")
        for i in range(12):
            m.tube([(-0.1, -0.006, 0.14 + i * 0.024), (0.1, -0.006, 0.14 + i * 0.024)], 0.008, "zinc", 8)
        m.transforme(d, T(0, 0.02, 0.06, rx=-0.45))
        m.collision(-0.34, 0.34, -0.34, 0.34, 0, 0.44)
    else:
        seau(m, (0, 0, 0), v["bois"])
        m.collision(-0.14, 0.14, -0.14, 0.14, 0, 0.28)
    if g in ("pelle", "pioche", "rateau", "houe", "fourche", "marteau", "scie"):
        x0, x1, y0, y1, z0, z1 = bornes(m)
        m.transforme(0, T(-(x0 + x1) / 2, -(y0 + y1) / 2, -z0))
        m.collision(-(x1 - x0) / 2, (x1 - x0) / 2, -(y1 - y0) / 2, (y1 - y0) / 2, 0, z1 - z0)


GAB_OUTIL = Gabarit("outil", "Outil de ferme, de chantier ou de ménage posé au sol (les longs outils sont couchés)",
    dict(genre=choix("pelle", OUTILS, "sorte d'outil"), longueur=nombre(1.35, 1.0, 4.0, "en m : outils à manche et échelle"),
         metal=choix("fer_rouille", ["fer_rouille", "fer"], "parties métalliques"), bois=choix("cypres", BOIS, "seau : douves")),
    12000, False, outil_dims, outil, hauteur_libre=True)


# ------------------------------------------------------------------ poulailler
def poulailler_dims(v):
    return (v["largeur"] + (v["parcours"] * 1.0) + 0.5, None, v["hauteur"] + 0.1)


def poulailler(m, v):
    W, H, mat = v["largeur"], v["hauteur"], v["bois"]
    D = min(1.6, W * 0.8)
    F = H * 0.28
    z1 = H * 0.8
    lp = v["parcours"]
    d_, nc_ = m.depuis(), len(m.colliders)
    hx, hy = W / 2, D / 2
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.boite(sx * (hx - 0.05) - 0.045, sx * (hx - 0.05) + 0.045, sy * (hy - 0.05) - 0.045, sy * (hy - 0.05) + 0.045, 0, F, "cypres_sombre")
    m.boite(-hx, hx, -hy, hy, F, F + 0.05, "cypres_sombre")
    n = int(W / 0.15)
    for i in range(n):
        x = -hx + (i + 0.5) * W / n
        porte = abs(x - W * 0.2) < 0.17
        for sy in (-1, 1):
            top = z1 + 0.16 * (sy < 0)
            z0 = F + 0.05 if not (porte and sy < 0) else F + 0.45
            m.planche((x, sy * hy, z0), (x, sy * hy, top), W / n - 0.008, 0.024, mat, dehors=(0, sy, 0), var=0.3, segments=2)
    for i in range(int(D / 0.15)):
        y = -hy + (i + 0.5) * D / int(D / 0.15)
        top = z1 + 0.16 * (0.5 - y / D)
        for sx in (-1, 1):
            m.planche((sx * hx, y, F + 0.05), (sx * hx, y, top), D / int(D / 0.15) - 0.008, 0.024, mat, dehors=(sx, 0, 0), var=0.3, segments=2)
    m.boite(W * 0.2 - 0.16, W * 0.2 + 0.16, -hy + 0.014, -hy + 0.02, F + 0.05, F + 0.45, "sombre", var=0.0)
    a = math.atan2(0.16, D)
    m.boite(-hx - 0.14, hx + 0.14, -hy - 0.18, hy + 0.14, z1 + 0.09, z1 + 0.115, v["toit"] if v["toit"] == "tole_rouillee" else "goudron", rot=(-a, 0, 0), centre=(0, 0, z1 + 0.1))
    d = m.depuis()                                                    # rampe
    m.boite(-0.13, 0.13, 0, math.hypot(F, 0.75), -0.02, 0.0, "pin", fil=[0, 1, 0])
    for i in range(6):
        y = 0.1 + i * 0.15
        m.boite(-0.13, 0.13, y - 0.015, y + 0.015, 0.001, 0.02, "cypres")
    m.transforme(d, T(W * 0.2, -hy - 0.74, 0.03, rx=math.atan2(F, 0.75)))
    m.collision(-hx, hx, -hy, hy, F, z1 + 0.16)
    m.collision(-hx, hx, -hy, hy, 0, F)
    if lp:                                                            # parcours grillagé sur le côté
        x0, x1 = hx + 0.03, hx + 0.03 + lp
        hz = min(1.1, H * 0.75)
        for x in (x0 + 0.02, (x0 + x1) / 2, x1):
            for sy in (-1, 1):
                m.boite(x - 0.035, x + 0.035, sy * hy - 0.035, sy * hy + 0.035, 0, hz, "cypres_sombre")
        for sy in (-1, 1):
            for z in (0.05, hz - 0.03):
                m.boite(x0, x1, sy * hy - 0.02, sy * hy + 0.02, z, z + 0.04, "cypres", fil=[1, 0, 0])
        for x in (x1,):
            for z in (0.05, hz - 0.03):
                m.boite(x - 0.02, x + 0.02, -hy, hy, z, z + 0.04, "cypres", fil=[0, 1, 0])
        fil = 0.0022

        def grillage(p0, u, w, h):
            p0, u = V(*p0), V(*u)
            pas = 0.11
            for s in (-1, 1):
                c = -h
                while c < w + h:
                    a0, a1 = (c, 0.0), (c + s * h, h)
                    if s < 0:
                        a0, a1 = (c, 0.0), (c - h, h)
                    (s0, t0), (s1, t1) = a0, a1
                    ta, tb = 0.0, 1.0
                    ds = s1 - s0
                    for lim, sens in ((0.0, 1), (w, -1)):
                        va, vb = (s0 - lim) * sens, (s1 - lim) * sens
                        if va < 0 and vb < 0:
                            tb = -1
                        elif va < 0:
                            ta = max(ta, va / (va - vb))
                        elif vb < 0:
                            tb = min(tb, va / (va - vb))
                    if tb - ta > 0.02:
                        m.tube([p0 + u * (s0 + ds * ta) + V(0, 0, t0 + (t1 - t0) * ta), p0 + u * (s0 + ds * tb) + V(0, 0, t0 + (t1 - t0) * tb)], fil, "fer", 3, lisse=False)
                    c += pas
        for sy in (-1, 1):
            grillage((x0, sy * hy, 0.07), (1, 0, 0), lp, hz - 0.1)
            m.collision(x0, x1, sy * hy - 0.03, sy * hy + 0.03, 0, hz)
        grillage((x1, -hy, 0.07), (0, 1, 0), D, hz - 0.1)
        m.collision(x1 - 0.03, x1 + 0.03, -hy, hy, 0, hz)
    for _ in range(int(60 * (W + lp))):                               # paille
        x, y = m.r.uniform(-hx, hx + lp), m.r.uniform(-hy - 0.3, hy)
        a, lg = m.r.uniform(0, 6.3), m.r.uniform(0.04, 0.13)
        m.tube([(x, y, 0.004), (x + lg * math.cos(a), y + lg * math.sin(a), m.r.uniform(0.004, 0.02))], 0.0025, "toile", 3, var=0.4)
    place(m, d_, nc_, T(-lp / 2, 0.2, 0))


GAB_POULAILLER = Gabarit("poulailler", "Poulailler de planches sur pieds, rampe et parcours grillagé (sans animaux)",
    dict(largeur=nombre(1.8, 1.2, 3.0, "de la cabane, en m"), hauteur=nombre(1.7, 1.2, 2.2, "en m"), parcours=nombre(1.6, 0.0, 3.0, "longueur de l'enclos grillagé, en m (0 : aucun)"),
         bois=choix("cypres", BOIS, "planches"), toit=choix("tole_rouillee", ["tole_rouillee", "goudron"], "couverture")),
    30000, False, poulailler_dims, poulailler, hauteur_libre=True)


# ------------------------------------------------------------------ séchoirs : filets, linge
def sechoir_dims(v):
    return (v["longueur"] + 0.25, None, v["hauteur"] + 0.1)


def sechoir(m, v):
    L, H, g = v["longueur"], v["hauteur"], v["genre"]
    hx = L / 2
    n = max(1, int(round(L / 2.2)))
    xs = [-hx + i * L / n for i in range(n + 1)]
    for x in xs:
        m.tube([(x, 0, 0), (x + m.r.uniform(-.03, .03), 0, H + 0.05)], 0.055, "cypres_sombre", 9, r1=0.045)
        if g == "filet":
            m.tube([(x, -0.09, 0), (x, 0, H * 0.55)], 0.03, "cypres_sombre", 7)
        m.collision(x - 0.06, x + 0.06, -0.06, 0.06, 0, H)
    if g == "filet":
        m.tube([(-hx - 0.1, 0, H), (hx + 0.1, 0, H)], 0.035, "pin", 8)
        pas = 0.11
        for a, b in zip(xs, xs[1:]):
            lg = b - a
            fond_ = m.r.uniform(0.18, 0.35)
            ventre = m.r.uniform(-0.14, 0.14)
            bas = lambda s: fond_ + 0.22 * (abs(2 * s - 1) ** 2) + 0.05 * math.sin(s * 19)

            def pt(s, t):
                return V(a + 0.05 + s * (lg - 0.1), ventre * math.sin(PI * s) * math.sin(PI * t * 0.8) + 0.05 * math.sin(s * 23 + t * 3), H - 0.02 - (H - bas(s)) * t - 0.08 * math.sin(PI * s * 3) ** 2 * t * (1 - t))
            ni, nj = int(lg / pas), int((H - 0.3) / pas)
            for i in range(ni + 1):
                m.tube([pt(i / ni, j / 8) for j in range(9)], 0.0032, "corde", 3, lisse=False, var=0.3)
            for j in range(nj + 1):
                m.tube([pt(i / 14, j / nj) for i in range(15)], 0.0032, "corde", 3, lisse=False, var=0.3)
            m.tube([pt(i / 16, 1.0) for i in range(17)], 0.012, "corde", 5)
            for i in range(0, 17, 2):
                p = pt(i / 16, 1.0)
                m.tour([(0, -0.03), (0.028, -0.014), (0.028, 0.014), (0, 0.03)], 8, "cypres_sombre" if i % 4 else "fer", centre=tuple(p + V(0, 0, -0.03)), lisse=True)
    else:                                                              # linge
        for y in (-0.0,):
            for a, b in zip(xs, xs[1:]):
                corde_pts = lambda s: V(a + s * (b - a), y, H - 0.02 - 0.09 * 4 * s * (1 - s))
                m.tube([corde_pts(i / 10) for i in range(11)], 0.006, "corde", 5)
                s = 0.05
                while s < 0.86:
                    lg = m.r.uniform(0.3, 0.75)
                    ds = lg / (b - a)
                    if s + ds > 0.96:
                        break
                    hh = m.r.uniform(0.45, min(1.1, H - 0.4))
                    mat = m.r.choice(("toile_blanche", "toile_blanche", "toile_blanche", "toile_bleue", "toile", "toile_rayee"))
                    vent, ph = v["vent"], m.r.uniform(0, 6)
                    secs = []
                    for i in range(9):
                        u = s + ds * i / 8
                        p0 = corde_pts(u)
                        prof = []
                        for k in range(7):
                            t = k / 6
                            yy = vent * 0.4 * hh * t ** 1.4 + 0.035 * math.sin(i * 1.7 + ph) * (0.3 + t)
                            prof.append(V(p0.x + 0.02 * t * math.sin(ph + k), p0.y + yy, p0.z + 0.012 - hh * t * (1 - vent * 0.12 * t)))
                        secs.append(prof + [q + V(0, 0.004, 0) for q in reversed(prof)])
                    m.loft(secs, mat, lisse=True, biseau=0.0, var=0.06, fil=(0, 0, 1))
                    for u in (s + ds * 0.08, s + ds * 0.92):
                        p = corde_pts(u)
                        m.boite(p.x - 0.008, p.x + 0.008, p.y - 0.012, p.y + 0.014, p.z - 0.03, p.z + 0.05, "pin")
                    s += ds + m.r.uniform(0.04, 0.12) / (b - a)


GAB_SECHOIR = Gabarit("sechoir", "Séchoir en plein air : filets de pêche ou linge sur une corde",
    dict(genre=choix("filet", ["filet", "linge"], "ce qui sèche"), longueur=nombre(4.0, 2.0, 8.0, "en m"), hauteur=nombre(1.9, 1.5, 2.6, "en m"),
         vent=nombre(0.4, 0.0, 1.0, "linge : soulevé par le vent")),
    60000, False, sechoir_dims, sechoir, hauteur_libre=True)


# ------------------------------------------------------------------ tombes
def tombe_dims(v):
    g = v["genre"]
    if g == "caveau":
        return (1.6, 2.7, None)
    return (0.85, None, None)


def tombe(m, v):
    g, H, mat = v["genre"], v["hauteur"], v["matiere"]
    mm = "pierre" if mat == "pierre" else ("brique_chaulee" if mat == "chaux" else "cypres_sombre")
    if g == "stele":
        w = 0.7
        arc = [(-w / 2, 0.14), (w / 2, 0.14), (w / 2, H - 0.2)] + [(w / 2 * math.cos(PI * k / 12), H - 0.2 + 0.2 * math.sin(PI * k / 12)) for k in range(1, 12)] + [(-w / 2, H - 0.2)]
        d = m.depuis()
        m.prisme(arc, -0.045, 0.045, "xz", mm, fil=(0, 0, 1), biseau=0.014, var=0.08, **({"uv": plan()} if mm == "brique_chaulee" else {}))
        if v["nom"]:
            m.texte(v["nom"], (0, -0.046, H - 0.34), 0.062, "charbon", w * 0.85)
            m.texte(v["dates"], (0, -0.046, H - 0.45), 0.046, "charbon", w * 0.8) if v["dates"] else None
        m.boite(-0.016, 0.016, -0.052, -0.045, H - 0.23, H - 0.08, mm)
        m.boite(-0.05, 0.05, -0.0525, -0.0452, H - 0.155, H - 0.127, mm)
        m.transforme(d, T(0, 0, 0, rx=m.r.uniform(-0.04, 0.03)))
        m.boite(-w / 2 - 0.06, w / 2 + 0.06, -0.1, 0.1, 0, 0.14, "pierre", biseau=0.02)
        m.collision(-w / 2, w / 2, -0.09, 0.09, 0, H)
    elif g == "croix":
        e = 0.09
        d = m.depuis()
        m.boite(-e / 2, e / 2, -e / 3, e / 3, 0.0, H, mm if mm != "brique_chaulee" else "peint_blanc", fil=[0, 0, 1], biseau=0.008)
        m.boite(-0.32, 0.32, -e / 3 - 0.012, e / 3 + 0.012, H - 0.3, H - 0.21, mm if mm != "brique_chaulee" else "peint_blanc", fil=[1, 0, 0], biseau=0.008)
        for x in (-0.012, 0.012):
            m.rivet((x, -e / 3 - 0.012, H - 0.255), (0, -1, 0), "fer_rouille", 0.008)
        if v["nom"]:
            m.texte(v["nom"], (0, -e / 3 - 0.013, H - 0.257), 0.04, "charbon" if mm != "cypres_sombre" else "peint_blanc", 0.56)
        m.transforme(d, T(0, 0, -0.0, rx=0.0))
        for _ in range(26):
            r = m.r.uniform(0.025, 0.065)
            m.pierre((m.r.uniform(-.3, .3), m.r.uniform(-.14, .08), r * 0.7), (r, r * .9, r * .75), "pierre", cap=m.r.uniform(0, 3), var=0.3, biseau=0.0)
        m.collision(-0.32, 0.32, -0.1, 0.1, 0, H)
    else:                                                             # caveau hors sol, à la louisianaise
        w, l = 1.25, 2.35
        h = max(0.9, H - 0.35)
        m.boite(-w / 2 - 0.12, w / 2 + 0.12, -l / 2 - 0.12, l / 2 + 0.12, 0, 0.14, "mur_brique_sombre", uv=plan(), biseau=0.01)
        m.boite(-w / 2, w / 2, -l / 2, l / 2, 0.14, h, "mur_brique_blanche" if mm != "pierre" else "mur_pierre", uv=plan(), biseau=0.015)
        arc = [(-w / 2 - 0.06, h)] + [((w / 2 + 0.06) * -math.cos(PI * k / 14), h + 0.34 * math.sin(PI * k / 14)) for k in range(1, 14)] + [(w / 2 + 0.06, h)]
        m.prisme(arc, -l / 2 - 0.05, l / 2 + 0.05, "xz", "mur_brique_blanche" if mm != "pierre" else "mur_pierre", uv=plan(), biseau=0.02)
        m.boite(-0.46, 0.46, -l / 2 - 0.035, -l / 2 + 0.01, 0.32, h - 0.12, "pierre", biseau=0.02, var=0.05)
        if v["nom"]:
            m.texte(v["nom"], (0, -l / 2 - 0.036, h - 0.32), 0.085, "charbon", 0.82)
            m.texte(v["dates"], (0, -l / 2 - 0.036, h - 0.48), 0.06, "charbon", 0.8) if v["dates"] else None
        m.boite(-0.03, 0.03, -0.02 - l / 2 - 0.05, -l / 2 + 0.02, h + 0.33, h + 0.68, "fer_rouille")
        m.boite(-0.13, 0.13, -l / 2 - 0.068, -l / 2 - 0.042, h + 0.53, h + 0.58, "fer_rouille")
        m.collision(-w / 2 - 0.1, w / 2 + 0.1, -l / 2 - 0.1, l / 2 + 0.1, 0, h + 0.3)


GAB_TOMBE = Gabarit("tombe", "Tombe : stèle, croix de bois ou caveau hors sol (noms inventés)",
    dict(genre=choix("stele", ["stele", "croix", "caveau"], "sorte de tombe"), hauteur=nombre(1.0, 0.6, 2.0, "en m"), matiere=choix("pierre", ["pierre", "chaux", "bois"], "pierre, brique chaulée ou bois"),
         nom=texte("E. BOUDREAUX", 18, "nom gravé (inventé ; vide : aucun)"), dates=texte("1851 - 1919", 14, "dates")),
    12000, False, tombe_dims, tombe, hauteur_libre=True)


# ------------------------------------------------------------------ foyers
def foyer_dims(v):
    g = v["genre"]
    if g == "feu_de_camp":
        return (1.25, 1.25, None)
    if g == "brasero":
        return (0.75, 0.75, None)
    if v["abri"]:
        return (4.6, 4.6, None)
    return (2.0, 2.0, None)


def buche(m, p0, p1, r):
    """Branche à demi brûlée de p0 (bois) vers p1 (charbon) : tordue, inégale, bout éclaté."""
    def pt(t):
        return p0.lerp(p1, t) + V(m.r.uniform(-.016, .016), m.r.uniform(-.016, .016), m.r.uniform(-.008, .012))
    a, b, c = pt(0.0), pt(0.3), pt(0.58)
    m.tube([a, b, c], r, "cypres_sombre", 7, lisse=False, var=0.3)
    d, e = pt(0.78), pt(0.92)
    m.tube([c, d, e], r * 0.86, "charbon", 6, r1=r * 0.6, lisse=False, var=0.4)
    for _ in range(7):
        s = m.r.uniform(.014, .034)
        q = c.lerp(p1, m.r.uniform(0.3, 1.0))
        m.pierre((q.x, q.y, q.z + m.r.uniform(-.01, .025)), (s, s * .7, s * .6), "charbon", cap=m.r.uniform(0, 3), bosse=0.35, biseau=0.0, var=0.4)


def braises(m, rayon, z, n):
    for _ in range(n):
        a, t = m.r.uniform(0, 6.3), m.r.random() ** 0.5
        r = m.r.uniform(0.016, 0.042)
        m.pierre((rayon * t * math.cos(a), rayon * t * math.sin(a), z + r * 0.5), (r, r * .8, r * .55), "charbon" if m.r.random() < 0.82 else "toile", cap=a, var=0.4, bosse=0.3, biseau=0.0)


def foyer(m, v):
    foyer_(m, v)
    poser(m)


def foyer_(m, v):
    g = v["genre"]
    if g == "feu_de_camp":
        for k in range(13):
            a = 2 * PI * k / 13 + m.r.uniform(-.06, .06)
            r = m.r.uniform(0.085, 0.13)
            m.pierre((0.5 * math.cos(a), 0.5 * math.sin(a), r * 0.6), (r, r * 0.8, r * 0.7), "pierre", cap=a + PI / 2, var=0.3, bosse=0.2, biseau=0.0)
        m.tour([(0, 0), (0.43, 0), (0.3, 0.03), (0, 0.045)], 20, "mortier", var=0.2)
        for k in range(6):
            a = 2 * PI * k / 6 + m.r.uniform(-.45, .45)
            p0 = V(m.r.uniform(.3, .43) * math.cos(a), m.r.uniform(.3, .43) * math.sin(a), 0.07)
            p1 = V(m.r.uniform(-.1, .1), m.r.uniform(-.1, .1), m.r.uniform(0.07, 0.2))
            buche(m, p0, p1, m.r.uniform(0.032, 0.052))
        braises(m, 0.26, 0.035, 70)
        if v["marmite"]:
            for k in range(3):
                a = 2 * PI * k / 3 + 0.4
                m.tube([(0.55 * math.cos(a), 0.55 * math.sin(a), 0), (0.02 * math.cos(a), 0.02 * math.sin(a), 1.05)], 0.014, "fer_rouille", 6)
            m.tube([(0, 0, 1.05), (0, 0, 0.66)], 0.006, "fer", 5)
            m.tour([(0, 0.36), (0.1, 0.36), (0.16, 0.45), (0.15, 0.56), (0.165, 0.58), (0.14, 0.58), (0.13, 0.55), (0, 0.55)], 18, "fer", lisse=True)
            m.tube([(-0.15, 0, 0.57), (0, 0, 0.66), (0.15, 0, 0.57)], 0.006, "fer", 5)
        m.collision(-0.55, 0.55, -0.55, 0.55, 0, 0.2)
    elif g == "brasero":                                              # vieux fût percé sur trois briques
        for k in range(3):
            a = 2 * PI * k / 3 + 0.3
            d = m.depuis()
            m.boite(-0.11, 0.11, -0.055, 0.055, 0.0, 0.13, "brique", var=0.3, biseau=0.01)
            m.transforme(d, T(0.22 * math.cos(a), 0.22 * math.sin(a), 0, rz=a))
        d = m.depuis()
        m.tour([(0, 0.13), (0.29, 0.13), (0.295, 0.16), (0.29, 0.9), (0.302, 0.915), (0.29, 0.93), (0.275, 0.915), (0.278, 0.17), (0, 0.17)], 40, "fer_rouille", lisse=True, biseau=0.0, var=0.05)
        for z in (0.39, 0.66):
            m.tour([(0.29, -0.022), (0.306, 0.0), (0.29, 0.022)], 40, "fer_rouille", centre=(0, 0, z), lisse=True, biseau=0.0, var=0.25)
        m.cabosse(d, 0.006, 4.0)
        for rang, z in ((0, 0.24), (1, 0.31), (0, 0.5)):
            for k in range(11):
                a = 2 * PI * (k + 0.5 * rang) / 11 + m.r.uniform(-.05, .05)
                if z > 0.45 and k % 3:
                    continue
                d = m.depuis()
                m.tour([(0, -0.004), (m.r.uniform(.017, .028), -0.004), (0.016, 0.004), (0, 0.004)], 9, "sombre", axe="y", biseau=0.0, var=0.0)
                m.transforme(d, T(0.295 * math.sin(a), -0.295 * math.cos(a), z, rz=a))
        d = m.depuis()
        braises(m, 0.24, 0.0, 70)
        m.transforme(d, T(0, 0, 0.82))
        m.tour([(0, 0.17), (0.27, 0.17), (0.27, 0.84), (0, 0.84)], 16, "charbon", var=0.1)
        for k in range(3):
            a = m.r.uniform(0, 6.3)
            buche(m, V(0.13 * math.cos(a), 0.13 * math.sin(a), 0.84), V(-0.18 * math.cos(a + 0.5), -0.18 * math.sin(a + 0.5), 0.96), 0.035)
        m.collision(-0.31, 0.31, -0.31, 0.31, 0, 0.93)
    else:                                                             # four à pain
        m.boite(-0.85, 0.85, -0.85, 0.85, 0, 0.75, "mur_brique", uv=plan(), fil=[0, 0, 1], biseau=0.0)
        m.boite(-0.93, 0.93, -0.93, 0.93, 0.75, 0.86, "mur_pierre", uv=plan(), biseau=0.01)
        profil = [(0.8 * math.cos(PI / 2 * k / 8), 0.86 + 0.68 * math.sin(PI / 2 * k / 8)) for k in range(9)]
        profil[-1] = (0.0, profil[-1][1])
        m.tour([(0, 0.86)] + profil, 28, "mur_brique", uv="cyl_z", lisse=True, biseau=0.0, fil=(0, 0, 1))
        arc = [(-0.34, 0.86), (0.34, 0.86), (0.34, 1.12)] + [(0.34 * math.cos(PI * k / 10), 1.12 + 0.24 * math.sin(PI * k / 10)) for k in range(1, 10)] + [(-0.34, 1.12)]
        m.prisme(arc, -0.88, -0.58, "xz", "mur_brique_sombre", uv=plan(), biseau=0.01)
        m.prisme([(x * 0.72, 0.861 + (z - 0.86) * 0.78) for x, z in arc], -0.885, -0.875, "xz", "sombre", biseau=0.0)
        m.boite(-0.14, 0.14, 0.2, 0.48, 1.3, 1.95, "mur_brique", uv=plan(), biseau=0.01)
        m.boite(-0.17, 0.17, 0.17, 0.51, 1.95, 2.02, "mur_brique_sombre", uv=plan(), biseau=0.01)
        m.boite(-0.93, 0.93, -0.93, 0.93, 0, 0.06, "mur_pierre", uv=plan())
        m.collision(-0.9, 0.9, -0.9, 0.9, 0, 1.5)
        if v["abri"]:
            for sx in (-1, 1):
                for sy in (-1, 1):
                    m.boite(sx * 2.05 - 0.08, sx * 2.05 + 0.08, sy * 2.05 - 0.08, sy * 2.05 + 0.08, 0, 2.3, "cypres_sombre")
                    m.collision(sx * 2.05 - 0.09, sx * 2.05 + 0.09, sy * 2.05 - 0.09, sy * 2.05 + 0.09, 0, 2.3)
                m.boite(sx * 2.05 - 0.06, sx * 2.05 + 0.06, -2.2, 2.2, 2.3, 2.44, "cypres_sombre", fil=[0, 1, 0])
            a = math.atan(0.3)
            for sy in (-1, 1):
                for i in range(int(4.6 / 0.3)):
                    x = -2.3 + (i + 0.5) * 4.6 / int(4.6 / 0.3)
                    m.planche((x, sy * 2.3, 2.44), (x, 0, 3.13), 4.6 / int(4.6 / 0.3) + 0.005, 0.03, "tole_rouillee" if m.r.random() < 0.55 else "tole", dehors=(0, sy * 0.3, 1), var=0.25)
                m.boite(-2.05, 2.05, sy * 0.05 - 0.04, sy * 0.05 + 0.04, 2.95, 3.05, "cypres_sombre", fil=[1, 0, 0])
            for sx in (-1, 1):
                m.boite(sx * 2.05 - 0.05, sx * 2.05 + 0.05, -0.06, 0.06, 2.44, 3.04, "cypres_sombre")
            d = m.depuis()
            from gabarits import seau
            seau(m, (1.3, -0.9, 0), "cypres")
            m.tube([(-1.35, -0.3, 0), (-1.3, 0.35, 1.5)], 0.02, "pin", 8)
            m.boite(-1.45, -1.21, 0.3, 0.55, 1.5, 1.52, "pin", rot=(1.15, 0, 0), centre=(-1.3, 0.35, 1.5))
            m.collision_points([(sx * 2.3, sy * 2.3, 2.45) for sx in (-1, 1) for sy in (-1, 1)] + [(-2.3, 0, 3.15), (2.3, 0, 3.15)])


GAB_FOYER = Gabarit("foyer", "Feu et cuisson dehors : feu de camp éteint, brasero, four à pain (avec ou sans abri)",
    dict(genre=choix("feu_de_camp", ["feu_de_camp", "brasero", "four"], "sorte de foyer"), marmite=oui(False, "feu de camp : marmite sur trépied"), abri=oui(False, "four : toit de tôle sur quatre poteaux")),
    40000, False, foyer_dims, foyer, hauteur_libre=True)


# ------------------------------------------------------------------ poteaux indicateurs
def indicateur_dims(v):
    return (None, None, v["hauteur"] + 0.1) if False else (1.9, None, v["hauteur"] + 0.1)


def indicateur(m, v):
    H, bois = v["hauteur"], v["bois"]
    peint = v["peinture"]
    m.boite(-0.065, 0.065, -0.065, 0.065, 0, H - 0.1, "cypres_sombre", fil=[0, 0, 1], biseau=0.01)
    m.prisme([(-0.075, H - 0.1), (0.075, H - 0.1), (0, H)], -0.075, 0.075, "xz", "cypres_sombre", biseau=0.008)
    noms = [t for t in (v["texte1"], v["texte2"], v["texte3"], v["texte4"]) if t]
    z = H - 0.24
    for i, t in enumerate(noms):
        s = 1 if i % 2 == 0 else -1
        ang = (0.0, 0.0, 0.62, -0.55)[i] + m.r.uniform(-0.06, 0.06)
        d = m.depuis()
        pts = [(-0.09, -0.075), (0.68, -0.075), (0.82, 0.0), (0.68, 0.075), (-0.09, 0.075)]
        m.prisme([(s * a, b) for a, b in pts][::s], -0.092, -0.067, "xz", peint, fil=(1, 0, 0), biseau=0.006, var=0.2)
        m.texte(t, (s * 0.33, -0.0925, 0), 0.075, "charbon" if peint in ("peint_blanc", "peint_creme", "bois_blanchi", "pin") else "peint_blanc", 0.6)
        for x in (-0.03, 0.03):
            m.rivet((x, -0.094, 0.045), (0, -1, 0), "fer_rouille", 0.01)
        m.transforme(d, T(0, 0, z, rz=ang * s))
        z -= 0.19
    for _ in range(12):
        a, r = m.r.uniform(0, 6.3), m.r.uniform(0.04, 0.09)
        m.pierre((0.15 * math.cos(a), 0.15 * math.sin(a), r * 0.6), (r, r * .9, r * .7), "pierre", cap=a, var=0.3, biseau=0.0)
    m.collision(-0.09, 0.09, -0.09, 0.09, 0, H)


GAB_INDICATEUR = Gabarit("indicateur", "Poteau indicateur à planchettes fléchées (noms de lieux inventés)",
    dict(hauteur=nombre(2.0, 1.4, 3.0, "en m"), texte1=texte("BAYOU ROAD 2 MI", 18, "première planchette"), texte2=texte("FERRY", 18, "deuxième (vide : aucune)"),
         texte3=texte("", 18, "troisième"), texte4=texte("", 18, "quatrième"), peinture=choix("bois_blanchi", BOIS, "planchettes"), bois=choix("cypres_sombre", BOIS, "poteau")),
    14000, False, indicateur_dims, indicateur)


FAMILLES = [GAB_RECIPIENT, GAB_TAS, GAB_OUTIL, GAB_POULAILLER, GAB_SECHOIR, GAB_TOMBE, GAB_FOYER, GAB_INDICATEUR]
