"""Gabarits des ouvrages : tabliers de ponts et passerelles, quais, voie ferrée, pylônes, réservoirs, cheminées d'usine,
phare, ruines, tentes. Les éléments qui se raboutent (ponts, quais, voie) vont de x = -longueur/2 à +longueur/2."""
import math

from gabarits import BOIS, TOITS, Gabarit, T, choix, entier, nombre, oui, place
from gab_batiments import V, plan, plancher

PI = math.pi


def bati_treillis(m, x, y, z0, z1, d0, d1, n, mat, gros, petit, cote=4):
    """Fût à quatre membrures inclinées, traverses et croix de contreventement : demi-largeur d0 en bas, d1 en haut."""
    def coin(i, k):
        f = i / n
        d = d0 + (d1 - d0) * f
        sx, sy = ((-1, -1), (1, -1), (1, 1), (-1, 1))[k % 4]
        return (x + sx * d, y + sy * d, z0 + (z1 - z0) * f)
    for k in range(4):
        m.tube([coin(0, k), coin(n, k)], gros, mat, cote, lisse=False)
        for i in range(n):
            if i:
                m.tube([coin(i, k), coin(i, k + 1)], petit, mat, cote, lisse=False)
            m.tube([coin(i, k), coin(i + 1, k + 1)], petit * 0.7, mat, cote, lisse=False)
            m.tube([coin(i, k + 1), coin(i + 1, k)], petit * 0.7, mat, cote, lisse=False)
        m.tube([coin(n, k), coin(n, k + 1)], petit, mat, cote, lisse=False)


def echelle_(m, p0, p1, large, mat, pas=0.3):
    """Échelle droite de p0 à p1, large selon x."""
    a, b = V(*p0), V(*p1)
    L = (b - a).length
    for sx in (-1, 1):
        d = V(sx * large / 2, 0, 0)
        m.tube([a + d, b + d], 0.028, mat, 6, lisse=False)
    for i in range(1, int(L / pas)):
        p = a.lerp(b, i * pas / L)
        m.tube([p + V(-large / 2, 0, 0), p + V(large / 2, 0, 0)], 0.016, mat, 6, lisse=False)


def corde(m, a, b, fleche, r=0.02, n=10, mat="corde"):
    a, b = V(*a), V(*b)
    pts = [a.lerp(b, i / n) + V(0, 0, -fleche * 4 * (i / n) * (1 - i / n)) for i in range(n + 1)]
    m.tube(pts, r, mat, 6)


# ------------------------------------------------------------------ tabliers
def tablier_dims(v):
    if v["genre"] == "rail":
        return (v["longueur"] + 0.1, max(2.6, v["largeur"]) + 0.25 if v["garde_corps"] else 2.65, None)
    return (v["longueur"] + 0.1, v["largeur"] + 0.25, None)


def tablier(m, v):
    L, W, g, bois, gc = v["longueur"], v["largeur"], v["genre"], v["bois"], v["garde_corps"]
    hx = L / 2

    def planches_travers(z, ep=0.05, pas=0.22, mat=None, debord=0.0, zf=None):
        n = max(2, int(round(L / pas)))
        for i in range(n):
            x = -hx + (i + 0.5) * L / n
            zz = zf(x) if zf else z
            d = debord + m.r.uniform(-0.02, 0.02)
            m.planche((x, -W / 2 - d, zz - ep / 2), (x, W / 2 + d, zz - ep / 2), L / n - 0.018, ep, mat or bois, dehors=(0, 0, 1), var=0.22, segments=2)

    def rampes(z, h=1.0, pas=2.0, lisses=2, mat=None):
        n = max(1, int(round(L / pas)))
        for sy in (-1, 1):
            y = sy * (W / 2 - 0.06)
            for i in range(n + 1):
                x = -hx + 0.07 + i * (L - 0.14) / n
                m.boite(x - 0.06, x + 0.06, y - 0.06, y + 0.06, z - 0.02, z + h, mat or bois)
            for k in range(lisses):
                zz = z + h - 0.06 - k * (h - 0.1) / lisses
                m.planche((-hx, y, zz), (hx, y, zz), 0.1, 0.06, mat or bois, dehors=(0, 0, 1))
            m.collision(-hx, hx, y - 0.07, y + 0.07, z, z + h)

    if g == "pierre":
        m.boite(-hx, hx, -W / 2, W / 2, 0.0, 0.40, "mur_pierre", uv=plan(), biseau=0.0)
        nx, ny = max(4, int(L / 0.42)), max(3, int((W - 0.6) / 0.36))
        for i in range(nx):                                           # pavés de la chaussée
            for j in range(ny):
                x = -hx + (i + 0.5 + (j % 2) * 0.5) * L / nx
                if x > hx - L / nx / 2:
                    x -= L
                y = -W / 2 + 0.3 + (j + 0.5) * (W - 0.6) / ny
                m.boite(x - L / nx / 2 + 0.012, x + L / nx / 2 - 0.012, y - (W - 0.6) / ny / 2 + 0.012, y + (W - 0.6) / ny / 2 - 0.012, 0.40, 0.475 + m.r.uniform(-0.008, 0.008), "pierre", var=0.3, biseau=0.015)
        for sy in (-1, 1):
            y = sy * (W / 2 - 0.15)
            if gc:
                m.boite(-hx, hx, y - 0.14, y + 0.14, 0.40, 1.20, "mur_pierre", uv=plan(), biseau=0.0)
                n = max(2, int(L / 0.9))
                for i in range(n):
                    m.boite(-hx + i * L / n + 0.008, -hx + (i + 1) * L / n - 0.008, y - 0.19, y + 0.19, 1.20, 1.34, "pierre", var=0.2, biseau=0.02)
                m.collision(-hx, hx, y - 0.19, y + 0.19, 0.4, 1.34)
            else:
                m.boite(-hx, hx, y - 0.15, y + 0.15, 0.40, 0.55, "pierre", var=0.2, biseau=0.02)
        m.collision(-hx, hx, -W / 2, W / 2, 0, 0.48)
    elif g == "bois":
        for y in [-W / 2 + 0.2 + i * (W - 0.4) / max(1, int(W / 1.2)) for i in range(max(1, int(W / 1.2)) + 1)]:
            m.boite(-hx, hx, y - 0.11, y + 0.11, 0.0, 0.30, "cypres_sombre", fil=[1, 0, 0])
        planches_travers(0.38, 0.08, 0.26, debord=0.05)
        for y in (-W * 0.22, W * 0.22):                              # bandes de roulement
            for k in (-1, 0, 1):
                m.planche((-hx, y + k * 0.21, 0.40), (hx, y + k * 0.21, 0.40), 0.20, 0.04, "cypres", dehors=(0, 0, 1))
        if gc:
            rampes(0.38, 1.05, 2.0, 2)
        m.collision(-hx, hx, -W / 2, W / 2, 0, 0.42)
    elif g == "rail":
        for sy in (-1, 1):
            h = 1.15 if gc else 0.30
            yy = sy * (max(1.55, W / 2) - 0.12) if gc else sy * 0.85
            m.boite(-hx, hx, yy - 0.012, yy + 0.012, 0.015, h - 0.015, "fer_rouille", fil=[1, 0, 0])
            for z in (0.0, h - 0.02):
                m.boite(-hx, hx, yy - 0.12, yy + 0.12, z, z + 0.02, "fer_rouille", fil=[1, 0, 0])
            n = max(2, int(L / 0.9))
            for i in range(n + 1):
                x = -hx + 0.02 + i * (L - 0.04) / n
                for s in (-1, 1):
                    m.boite(x - 0.012, x + 0.012, yy + s * 0.013, yy + s * 0.11, 0.021, h - 0.022, "fer_rouille", biseau=0.0)
                    for k in range(int(h / 0.14)):
                        m.rivet((x + 0.013, yy + s * 0.06, 0.08 + k * 0.14), (1, 0, 0), "fer_rouille", 0.014)
            m.collision(-hx, hx, yy - 0.12, yy + 0.12, 0, h)
        n = max(3, int(round(L / 0.55)))
        for i in range(n):
            x = -hx + (i + 0.5) * L / n
            m.boite(x - 0.12, x + 0.12, -1.3, 1.3, 0.28, 0.40, "cypres_sombre", fil=[0, 1, 0])
        for sy in (-1, 1):
            rail(m, -hx, hx, sy * 0.7175, 0.40)
        m.collision(-hx, hx, -1.3, 1.3, 0.0, 0.40)
    elif g == "sentier":
        for y in (-W / 2 + 0.22, W / 2 - 0.22):
            m.tube([(-hx, y, 0.14), (-hx / 3, y + m.r.uniform(-.03, .03), 0.14), (hx / 3, y + m.r.uniform(-.03, .03), 0.14), (hx, y, 0.14)], 0.135, "cypres_sombre", 12)
        planches_travers(0.335, 0.06, 0.2)
        if gc:
            rampes(0.33, 0.95, 2.7, 2, "cypres")
        m.collision(-hx, hx, -W / 2, W / 2, 0, 0.34)
    elif g == "passerelle":
        for y in (-W / 2 + 0.14, W / 2 - 0.14):
            m.boite(-hx, hx, y - 0.06, y + 0.06, 0.0, 0.14, "cypres_sombre", fil=[1, 0, 0])
        planches_travers(0.19, 0.045, 0.18)
        if gc:
            for sy in (-1, 1):
                n = max(1, int(round(L / 2.0)))
                for i in range(n + 1):
                    x = -hx + 0.05 + i * (L - 0.1) / n
                    m.tube([(x, sy * (W / 2 + 0.02), 0.02), (x, sy * (W / 2 + 0.02), 1.0)], 0.045, "cypres", 8)
                for i in range(n):
                    corde(m, (-hx + 0.05 + i * (L - 0.1) / n, sy * (W / 2 + 0.02), 0.95), (-hx + 0.05 + (i + 1) * (L - 0.1) / n, sy * (W / 2 + 0.02), 0.95), 0.08)
                m.collision(-hx, hx, sy * (W / 2 + 0.02) - 0.05, sy * (W / 2 + 0.02) + 0.05, 0.19, 1.0)
        m.collision(-hx, hx, -W / 2, W / 2, 0, 0.19)
    elif g == "suspendue":
        fl = min(0.6, L * 0.04)
        zf = lambda x: 0.08 + fl * (x / hx) ** 2
        planches_travers(0, 0.04, 0.2, zf=zf)
        for sy in (-1, 1):
            y = sy * (W / 2 - 0.06)
            m.tube([(-hx + L * i / 16, y, zf(-hx + L * i / 16) - 0.055) for i in range(17)], 0.028, "corde", 6)
            for sx in (-1, 1):
                m.boite(sx * hx - 0.09, sx * hx + 0.09, sy * (W / 2 + 0.1) - 0.09, sy * (W / 2 + 0.1) + 0.09, 0.0, 1.5 + fl, "cypres_sombre")
                m.collision(sx * hx - 0.1, sx * hx + 0.1, sy * (W / 2 + 0.1) - 0.1, sy * (W / 2 + 0.1) + 0.1, 0, 1.5 + fl)
            main = [(-hx + L * i / 16, sy * (W / 2 + 0.06), zf(-hx + L * i / 16) + 0.95 + 0.35 * abs(-1 + i / 8) ** 4) for i in range(17)]
            m.tube(main, 0.026, "corde", 6)
            for i in range(1, 16, 1):
                x = -hx + L * i / 16
                m.tube([(x, sy * (W / 2 + 0.06), zf(x) + 0.95 + 0.35 * abs(-1 + i / 8) ** 4), (x, y, zf(x) - 0.05)], 0.008, "corde", 5)
            m.collision(-hx, hx, y - 0.05, y + 0.05, 0.3, 1.2)
        m.collision(-hx, hx, -W / 2, W / 2, 0.05, 0.1)
    elif g == "pieux":
        h = v["hauteur_pieux"]
        n = max(1, int(round(L / 2.4)))
        for i in range(n + 1):
            x = -hx + 0.12 + i * (L - 0.24) / n
            for sy in (-1, 1):
                m.tube([(x, sy * (W / 2 - 0.1), 0), (x + m.r.uniform(-.03, .03), sy * (W / 2 - 0.1), h + (0.28 if m.r.random() < 0.4 else -0.05))], 0.09, "cypres_sombre", 9, r1=0.075)
                m.collision(x - 0.09, x + 0.09, sy * (W / 2 - 0.1) - 0.09, sy * (W / 2 - 0.1) + 0.09, 0, h)
            m.boite(x + 0.09, x + 0.17, -W / 2, W / 2, h - 0.2, h - 0.07, "cypres_sombre", fil=[0, 1, 0])
        for y in (-W / 2 + 0.22, W / 2 - 0.22):
            m.boite(-hx, hx, y - 0.05, y + 0.05, h - 0.069, h - 0.02, "cypres_sombre", fil=[1, 0, 0])
        planches_travers(h + 0.03, 0.045, 0.19)
        if gc:
            rampes(h + 0.03, 0.95, 2.4, 2)
        m.collision(-hx, hx, -W / 2, W / 2, h - 0.1, h + 0.03)
    else:                                                             # caillebotis
        n = max(1, int(round(L / 1.8)))
        for i in range(n):
            x0, x1 = -hx + i * L / n + 0.015, -hx + (i + 1) * L / n - 0.015
            d, nc = m.depuis(), len(m.colliders)
            lg = x1 - x0
            for y in (-W / 2 + 0.1, W / 2 - 0.1):
                m.boite(-lg / 2, lg / 2, y - 0.045, y + 0.045, 0.0, 0.07, "cypres_sombre", fil=[1, 0, 0])
            k = max(3, int(round(lg / 0.14)))
            for j in range(k):
                x = -lg / 2 + (j + 0.5) * lg / k
                if m.r.random() > 0.04:
                    m.planche((x, -W / 2 + m.r.uniform(-.02, .02), 0.085), (x, W / 2 + m.r.uniform(-.02, .02), 0.085), lg / k - 0.03, 0.028, bois, dehors=(0, 0, 1), var=0.3, segments=2)
            m.collision(-lg / 2, lg / 2, -W / 2, W / 2, 0, 0.1)
            place(m, d, nc, T((x0 + x1) / 2, m.r.uniform(-0.04, 0.04), 0, rz=m.r.uniform(-0.02, 0.02)))


GAB_TABLIER = Gabarit("tablier", "Tablier de pont ou de passerelle, tronçon à rabouter (longueur en x)",
    dict(genre=choix("bois", ["pierre", "bois", "rail", "sentier", "passerelle", "suspendue", "pieux", "caillebotis"],
                     "pont routier de pierre, pont routier de bois, pont de chemin de fer métallique, pont de sentier, passerelle étroite, passerelle suspendue, passerelle sur pieux, caillebotis posé au sol"),
         longueur=nombre(8.0, 2.0, 24.0, "en m"), largeur=nombre(2.5, 0.8, 8.0, "en m (rail : au moins 2,6)"), garde_corps=oui(True, "parapet, rampes ou poutres hautes (rail)"),
         bois=choix("cypres", BOIS, "platelage (ponts de bois)"), hauteur_pieux=nombre(0.9, 0.4, 2.5, "pieux seulement : hauteur du platelage, en m")),
    60000, False, tablier_dims, tablier, hauteur_libre=True)


# ------------------------------------------------------------------ quai, ponton
def quai_dims(v):
    return (v["longueur"] + 0.15, v["largeur"] + 0.45, None)


def quai(m, v):
    L, W, h, bois = v["longueur"], v["largeur"], v["hauteur"], v["bois"]
    hx, hy = L / 2, W / 2
    nx, ny = max(1, int(round(L / 2.2))), max(1, int(round(W / 2.2)))
    for i in range(nx + 1):
        x = -hx + 0.16 + i * (L - 0.32) / nx
        for j in range(ny + 1):
            y = -hy + 0.16 + j * (W - 0.32) / ny
            bord = j == 0 or j == ny or i == 0 or i == nx
            haut = h + (m.r.uniform(0.2, 0.45) if v["pieux_hauts"] and bord and (i + j) % 2 == 0 and (j == 0 or j == ny) else -0.08)
            if bord or (i % 1 == 0):
                m.tube([(x, y, 0), (x + m.r.uniform(-.02, .02), y + m.r.uniform(-.02, .02), haut)], 0.13, "cypres_sombre", 11, r1=0.115)
                if haut > h:
                    m.tour([(0.119, -0.07), (0.128, -0.07), (0.128, -0.02), (0.119, -0.02)], 14, "fer_rouille", centre=(x, y, haut), lisse=True)
                    m.collision(x - 0.13, x + 0.13, y - 0.13, y + 0.13, h, haut)
                m.collision(x - 0.12, x + 0.12, y - 0.12, y + 0.12, 0, h - 0.1)
        m.boite(x + 0.13, x + 0.25, -hy + 0.02, hy - 0.02, h - 0.33, h - 0.12, "cypres_sombre", fil=[0, 1, 0])
        if h > 0.7:
            for j in range(ny):                                        # croix de contreventement
                y0, y1 = -hy + 0.16 + j * (W - 0.32) / ny, -hy + 0.16 + (j + 1) * (W - 0.32) / ny
                m.planche((x - 0.13, y0, 0.12), (x - 0.13, y1, h - 0.3), 0.13, 0.05, "cypres_sombre", dehors=(-1, 0, 0), segments=1)
                m.planche((x - 0.185, y0, h - 0.3), (x - 0.185, y1, 0.12), 0.13, 0.05, "cypres_sombre", dehors=(-1, 0, 0), segments=1)
    for j in range(ny + 1):
        y = -hy + 0.16 + j * (W - 0.32) / ny
        m.boite(-hx, hx, y - 0.07, y + 0.07, h - 0.119, h - 0.045, "cypres_sombre", fil=[1, 0, 0])
    n = max(3, int(round(L / 0.24)))
    for i in range(n):
        x = -hx + (i + 0.5) * L / n
        ext = [(-hy + 0.0, hy)]
        for y0, y1 in ext:
            if v["pieux_hauts"]:
                y0, y1 = -hy + 0.02, hy - 0.02
            m.planche((x, y0 + m.r.uniform(-.03, .02), h - 0.022), (x, y1 + m.r.uniform(-.02, .03), h - 0.022), L / n - 0.016, 0.045, bois, dehors=(0, 0, 1), var=0.24, segments=2)
    m.collision(-hx, hx, -hy, hy, h - 0.12, h)
    for sy in (-1, 1):
        y = sy * (hy + 0.01)
        m.boite(-hx, hx, y - 0.05, y + 0.05, h - 0.19, h - 0.05, "cypres_sombre", fil=[1, 0, 0])
    if v["defenses"]:                                                  # défenses de bois contre les coques, côté -y
        for i in range(max(2, int(L / 1.6))):
            x = -hx + (i + 0.5) * L / max(2, int(L / 1.6))
            m.tube([(x, -hy - 0.13, max(0.05, h - 0.9)), (x, -hy - 0.13, h - 0.02)], 0.085, "cypres_sombre", 9)
    if v["bittes"]:
        for i in range(max(2, int(L / 3.0))):
            x = -hx + 0.8 + i * (L - 1.6) / max(1, int(L / 3.0) - 1)
            y = -hy + 0.45
            m.tour([(0, 0), (0.15, 0), (0.15, 0.03), (0.09, 0.06), (0.075, 0.26), (0.13, 0.30), (0.12, 0.36), (0, 0.38)], 16, "fer_rouille", centre=(x, y, h), lisse=True)
            m.collision(x - 0.13, x + 0.13, y - 0.13, y + 0.13, h, h + 0.37)
        x, y = -hx + 0.8, -hy + 0.45
        pts = [(x + (0.2 + 0.05 * k / 90) * math.cos(k * 0.35) + 0.45, y + (0.2 + 0.05 * k / 90) * math.sin(k * 0.35), h + 0.024 + k * 0.0004) for k in range(90)]
        m.tube(pts, 0.022, "corde", 6)
    if v["echelle"]:
        d = m.depuis()
        echelle_(m, (0, 0, 0.02), (0, 0, h + 0.1), 0.45, "cypres", 0.28)
        m.transforme(d, T(hx - 0.7, -hy - 0.1, 0))


GAB_QUAI = Gabarit("quai", "Quai ou ponton de planches sur pieux, tronçon (longueur en x, l'eau du côté -y)",
    dict(longueur=nombre(8.0, 3.0, 20.0, "en m"), largeur=nombre(5.0, 1.2, 8.0, "en m"), hauteur=nombre(0.95, 0.4, 2.2, "hauteur du platelage, en m"),
         bois=choix("cypres", BOIS, "platelage"), pieux_hauts=oui(True, "têtes de pieux qui dépassent pour amarrer"), bittes=oui(False, "bittes d'amarrage de fonte et cordage"),
         defenses=oui(False, "défenses de bois côté eau"), echelle=oui(False, "échelle au bout")),
    50000, False, quai_dims, quai, hauteur_libre=True)


# ------------------------------------------------------------------ voie ferrée
def rail(m, x0, x1, y, z):
    profil = [(-0.065, 0), (0.065, 0), (0.065, 0.012), (0.012, 0.024), (0.012, 0.085), (0.034, 0.095), (0.034, 0.128), (0.022, 0.135),
              (-0.022, 0.135), (-0.034, 0.128), (-0.034, 0.095), (-0.012, 0.085), (-0.012, 0.024), (-0.065, 0.012)]
    m.prisme([(y + a, z + b) for a, b in profil], x0, x1, "yz", "fer_rouille", fil=(1, 0, 0), var=0.05)


def voie_dims(v):
    return (v["longueur"] + 0.05, 2.6 if v["ecartement"] == "normal" else 1.9, None)


def voie(m, v):
    L = v["longueur"]
    hx = L / 2
    e = 0.7175 if v["ecartement"] == "normal" else 0.457
    demi = 1.3 if v["ecartement"] == "normal" else 0.95
    zt = 0.0
    if v["ballast"]:
        m.prisme([(-demi, 0.0), (demi, 0.0), (demi - 0.22, 0.06), (-demi + 0.22, 0.06)], -hx, hx, "yz", "mortier", fil=(1, 0, 0), var=0.05)
        for _ in range(int(L * 2 * demi * 36)):
            y = m.r.uniform(-demi + 0.05, demi - 0.05)
            k = min(1.0, (demi - abs(y)) / 0.25)
            r = m.r.uniform(0.022, 0.045)
            z = 0.06 * k + r * 0.25
            x = m.r.uniform(-hx + r, hx - r)
            a = m.r.uniform(0, 6.3)
            u, w = V(math.cos(a), math.sin(a), 0) * r, V(-math.sin(a), math.cos(a), 0) * r * 0.8
            c = V(x, y, z)
            m.piece([c + u, c + w, c - u, c - w, c + V(0, 0, r * 0.8), c - V(0, 0, r * 0.5)], [[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4], [1, 0, 5], [2, 1, 5], [3, 2, 5], [0, 3, 5]],
                    "pierre", var=0.35, biseau=0.0)
        zt = 0.05
    n = max(2, int(round(L / 0.55)))
    for i in range(n):
        x = -hx + (i + 0.5) * L / n
        d = m.depuis()
        m.boite(-0.115, 0.115, -e - 0.45, e + 0.45, zt, zt + 0.13, "cypres_sombre", fil=[0, 1, 0], var=0.25, biseau=0.012)
        m.transforme(d, T(x, m.r.uniform(-0.04, 0.04), 0, rz=m.r.uniform(-0.03, 0.03)))
        for sy in (-1, 1):
            m.boite(x - 0.08, x + 0.08, sy * e - 0.11, sy * e + 0.11, zt + 0.13, zt + 0.142, "fer_rouille", biseau=0.002)
            for s in (-1, 1):
                m.rivet((x + 0.04 * s, sy * e + s * 0.085, zt + 0.142), (0, 0, 1), "fer_rouille", 0.018)
    for sy in (-1, 1):
        rail(m, -hx, hx, sy * e, zt + 0.141)
    m.collision(-hx, hx, -demi, demi, 0, zt + 0.13)
    for sy in (-1, 1):
        m.collision(-hx, hx, sy * e - 0.05, sy * e + 0.05, zt + 0.13, zt + 0.28)


GAB_VOIE = Gabarit("voie", "Tronçon de voie ferrée à rabouter : rails, traverses, ballast (longueur en x)",
    dict(longueur=nombre(8.0, 2.0, 16.0, "en m"), ecartement=choix("normal", ["normal", "etroit"], "voie normale, ou voie étroite de mine et de plantation"),
         ballast=oui(True, "lit de cailloux")),
    60000, False, voie_dims, voie, hauteur_libre=True)


# ------------------------------------------------------------------ pylônes : grue, chevalement, mât de charge
def pylone_dims(v):
    H = v["hauteur"]
    if v["genre"] == "grue":
        return (H * 0.55, 4.6, H + 1.5)
    if v["genre"] == "chevalement":
        return (H * 0.49 + 3.6, None, H + 1.2)
    return (H * 1.04 + 0.4, H * 0.68, H)


def poulie(m, x, y, z, r, mat="fer"):
    """Molette à rayons, axe selon y."""
    m.tour([(r - 0.09, -0.06), (r + 0.03, -0.08), (r - 0.03, 0), (r + 0.03, 0.08), (r - 0.09, 0.06)], 36, mat, centre=(x, y, z), axe="y", lisse=True)
    for k in range(8):
        a = 2 * PI * k / 8
        m.tube([(x, y, z), (x + (r - 0.07) * math.cos(a), y, z + (r - 0.07) * math.sin(a))], 0.035, mat, 6)
    m.tube([(x, y - 0.22, z), (x, y + 0.22, z)], 0.07, mat, 10)


def crochet(m, x, y, z, mat="fer"):
    m.boite(x - 0.14, x + 0.14, y - 0.07, y + 0.07, z, z + 0.36, mat, biseau=0.04)
    m.tube([(x, y, z), (x, y, z - 0.18), (x + 0.11, y, z - 0.28), (x + 0.04, y, z - 0.4), (x - 0.1, y, z - 0.36), (x - 0.11, y, z - 0.24)], 0.035, mat, 8)


def cabane_treuil(m, x, y, mat, toit_mat="tole_rouillee"):
    for sx in (-1, 1):
        m.boite(x + sx * 1.3 - 0.03, x + sx * 1.3 + 0.03, y - 1.1, y + 1.1, 0.1, 2.1, mat, fil=[0, 0, 1])
    for sy in (-1, 1):
        n = 11
        for i in range(n):
            u = x - 1.27 + (i + 0.5) * 2.54 / n
            if not (sy < 0 and 3 <= i <= 6):
                m.planche((u, y + sy * 1.08, 0.1), (u, y + sy * 1.08, 2.1), 2.54 / n - 0.01, 0.03, mat, dehors=(0, sy, 0), segments=1)
    m.boite(x - 1.25, x + 1.25, y - 1.04, y + 1.04, 0.1, 0.14, "cypres_sombre")
    for sy in (-1, 1):
        m.boite(x - 1.45, x + 1.45, min(0, sy * 1.3) + y, max(0, sy * 1.3) + y, 2.1, 2.16, toit_mat, rot=(-sy * 0.3, 0, 0), centre=(x, y, 2.55))
    m.collision(x - 1.33, x + 1.33, y - 1.1, y + 1.1, 0, 2.5)


def pylone(m, v):
    H, g = v["hauteur"], v["genre"]
    mat = "fer_rouille" if v["matiere"] == "fer" else "cypres_sombre"
    gros, petit = (0.09, 0.045) if v["matiere"] == "fer" else (0.17, 0.085)
    debut, nc = m.depuis(), len(m.colliders)
    if g == "grue":
        d0 = max(1.2, H * 0.075)
        for sx in (-1, 1):
            for sy in (-1, 1):
                m.boite(sx * d0 - 0.45, sx * d0 + 0.45, sy * d0 - 0.45, sy * d0 + 0.45, 0, 0.5, "mur_pierre", uv=plan(), biseau=0.03)
        hm = H * 0.86
        bati_treillis(m, 0, 0, 0.5, hm, d0, d0 * 0.45, max(5, int(H / 3)), mat, gros, petit)
        m.tour([(0, 0), (d0 * 0.75, 0), (d0 * 0.75, 0.3), (0, 0.3)], 24, "fer", centre=(0, 0, hm))
        za = hm + 0.3
        lj, lc = H * 0.38, H * 0.15
        for sy in (-1, 1):                                              # flèche horizontale en treillis et contre-flèche
            y = sy * 0.45
            m.tube([(-lc, y, za + 0.1), (lj, y, za + 0.1)], gros * 0.9, mat, 4, lisse=False)
            m.tube([(-lc, y, za + 1.1), (lj, y, za + 0.6)], gros * 0.8, mat, 4, lisse=False)
            n = int((lj + lc) / 1.2)
            for i in range(n):
                x0, x1 = -lc + i * (lj + lc) / n, -lc + (i + 1) * (lj + lc) / n
                zh = lambda x: za + 1.1 - 0.5 * (x + lc) / (lj + lc)
                m.tube([(x0, y, za + 0.1), ((x0 + x1) / 2, y, zh((x0 + x1) / 2)), (x1, y, za + 0.1)], petit * 0.7, mat, 4, lisse=False)
            m.tube([(0, y, H + 1.4), (lj * 0.9, y, za + 0.6)], 0.025, "fer", 6)
            m.tube([(0, y, H + 1.4), (-lc * 0.9, y, za + 1.05)], 0.025, "fer", 6)
        for x in (-lc, lj):
            m.boite(x - 0.08, x + 0.08, -0.5, 0.5, za + 0.02, za + 0.2, mat)
        for sy in (-1, 1):
            m.tube([(0, sy * 0.45, za), (0, 0, H + 1.45)], gros * 0.8, mat, 4, lisse=False)
        m.boite(-lc - 0.2, -lc + 1.6, -0.6, 0.6, za - 0.55, za + 0.04, "mur_pierre", uv=plan(), biseau=0.04)   # contrepoids
        m.boite(-1.6, -0.3, -0.75, 0.75, za + 0.02, za + 1.7, "tole_rouillee", biseau=0.0)                      # guérite
        xc = lj * 0.82
        poulie(m, xc, 0, za - 0.05, 0.28)
        zc = H * v["charge"]
        for dx in (-0.2, 0.2):
            m.tube([(xc + dx * 0.6, 0, za), (xc + dx * 0.15, 0, zc + 0.36)], 0.016, "fer", 6)
        crochet(m, xc, 0, zc)
        echelle_(m, (0, -d0 - 0.1, 0.5), (0, -d0 * 0.45 - 0.1, hm), 0.5, mat)
        m.collision(-d0 - 0.2, d0 + 0.2, -d0 - 0.2, d0 + 0.2, 0, hm)
        dec = -(lj - lc) / 2
    elif g == "chevalement":
        d0 = max(1.6, H * 0.11)
        hm = H * 0.9
        bati_treillis(m, 0, 0, 0.3, hm, d0, d0 * 0.55, max(4, int(H / 4.5)), mat, gros * 1.25, petit)
        for sx in (-1, 1):
            for sy in (-1, 1):
                m.boite(sx * d0 - 0.4, sx * d0 + 0.4, sy * d0 - 0.4, sy * d0 + 0.4, 0, 0.3, "mur_pierre", uv=plan(), biseau=0.03)
        xb = H * 0.36
        for sy in (-1, 1):                                              # jambes de force vers le treuil
            m.tube([(xb, sy * d0 * 0.8, 0.12), (d0 * 0.4, sy * d0 * 0.55, hm)], gros * 1.3, mat, 4, lisse=False)
            m.boite(xb - 0.4, xb + 0.4, sy * d0 * 0.8 - 0.4, sy * d0 * 0.8 + 0.4, 0, 0.25, "mur_pierre", uv=plan(), biseau=0.03)
        for f in (0.33, 0.62):
            m.tube([(xb + (d0 * 0.4 - xb) * f, -d0 * (0.8 - 0.25 * f), hm * f), (xb + (d0 * 0.4 - xb) * f, d0 * (0.8 - 0.25 * f), hm * f)], petit, mat, 4, lisse=False)
        m.boite(-d0 * 0.7, d0 * 0.7, -d0 * 0.7, d0 * 0.7, hm, hm + 0.18, mat)
        R = max(0.8, H * 0.06)
        for sy in (-0.35, 0.35):
            poulie(m, 0.1, sy, hm + 0.2 + R, R)
            for sx in (-1, 1):
                m.tube([(sx * d0 * 0.5, sy * 1.7, hm + 0.18), (0.1, sy * 1.7, hm + 0.2 + R)], 0.06, mat, 6)
            m.tube([(0.1 - R, sy, hm + 0.2 + R), (-R * 0.85, sy, 2.3)], 0.022, "fer", 6)
            m.tube([(0.1 + R * 0.45, sy, hm + 0.2 + R * 1.9), (xb * 1.05, sy, 1.6)], 0.022, "fer", 6)
        m.boite(-R * 0.85 - 0.6, -R * 0.85 + 0.6, -0.7, 0.7, 1.0, 2.3, "fer_rouille", biseau=0.03)              # cage
        cabane_treuil(m, xb * 1.05 + 1.0, 0, "cypres")
        m.tube([(xb * 1.05 - 0.2, -0.6, 1.6), (xb * 1.05 - 0.2, 0.6, 1.6)], 0.4, "cypres_sombre", 14)
        echelle_(m, (-d0 * 0.3, -d0 - 0.08, 0.3), (-d0 * 0.3, -d0 * 0.55 - 0.08, hm), 0.45, mat)
        m.collision(-d0 - 0.2, d0 + 0.2, -d0 - 0.2, d0 + 0.2, 0, hm)
        dec = -(xb + 2.3 - d0) / 2
    else:                                                              # mât de charge
        m.boite(-0.9, 0.9, -0.9, 0.9, 0, 0.6, "mur_pierre", uv=plan(), biseau=0.04)
        r = max(0.18, H * 0.016)
        m.tube([(0, 0, 0.6), (0, 0, H)], r, "cypres_sombre", 14, r1=r * 0.7)
        for f in (0.08, 0.5, 0.94):
            m.tour([(r + 0.005, 0), (r + 0.03, 0), (r + 0.03, 0.16), (r + 0.005, 0.16)], 16, "fer_rouille", centre=(0, 0, H * f), lisse=True)
        lb = H * 0.78
        bout = (lb * 0.82, 0, 1.4 + lb * 0.57)
        m.tube([(0.25, 0, 1.4), bout], r * 0.7, "cypres_sombre", 12, r1=r * 0.45)
        m.tube([(0, 0, H - 0.2), bout], 0.028, "fer", 6)
        for k, a in enumerate((2.2, 3.14, 4.1)):                        # haubans
            x, y = H * 0.4 * math.cos(a), H * 0.4 * math.sin(a)
            m.tube([(0, 0, H - 0.1), (x, y, 0.1)], 0.018, "fer", 5)
            m.boite(x - 0.2, x + 0.2, y - 0.2, y + 0.2, 0, 0.18, "mur_pierre", uv=plan(), biseau=0.02)
        zc = H * v["charge"]
        m.tube([bout, (bout[0], 0, zc + 0.36)], 0.018, "corde", 6)
        crochet(m, bout[0], 0, zc)
        m.tube([(0.4, -0.45, 1.0), (0.4, 0.45, 1.0)], 0.2, "cypres", 12)
        for sy in (-1, 1):
            m.boite(0.3, 0.5, sy * 0.52 - 0.04, sy * 0.52 + 0.04, 0.6, 1.25, "fer_rouille")
        m.collision(-r, r, -r, r, 0.6, H)
        m.collision(-0.9, 0.9, -0.9, 0.9, 0, 0.6)
        dec = -(bout[0] - H * 0.4) / 2
    place(m, debut, nc, T(dec, 0, 0))


GAB_PYLONE = Gabarit("pylone", "Grande charpente : grue à flèche, chevalement de mine à molettes, mât de charge de débarcadère",
    dict(genre=choix("grue", ["grue", "chevalement", "mat_de_charge"], "sorte d'engin"), hauteur=nombre(24.0, 8.0, 28.0, "en m (mât de charge : 8 à 18)"),
         matiere=choix("fer", ["fer", "bois"], "charpente métallique ou de bois (grue, chevalement)"), charge=nombre(0.3, 0.1, 0.7, "hauteur du crochet, en part de la hauteur totale")),
    90000, False, pylone_dims, pylone)


# ------------------------------------------------------------------ château d'eau, citerne
def reservoir_dims(v):
    D = v["diametre"]
    if v["genre"] == "citerne":
        return (D + 0.3, D + 0.3, None)
    return (D * 1.22, D * 1.22, v["hauteur"])


def cuve(m, z0, h, R, mat):
    """Cuve cylindrique : douves de bois cerclées ou viroles de tôle rivetées, fond et couvercle."""
    if mat == "tole":
        anneaux = max(2, int(round(h / 1.3)))
        for i in range(anneaux):
            a, b = z0 + i * h / anneaux, z0 + (i + 1) * h / anneaux
            rr_ = R + (0.012 if i % 2 else 0.0)
            m.tour([(rr_ - 0.02, 0), (rr_, 0), (rr_, b - a), (rr_ - 0.02, b - a)], 48, "tole_rouillee" if m.r.random() < 0.4 else "zinc", centre=(0, 0, a), lisse=True, var=0.12)
            for k in range(int(2 * PI * R / 0.22)):
                q = 2 * PI * k / int(2 * PI * R / 0.22)
                m.rivet((rr_ * math.cos(q), rr_ * math.sin(q), a + 0.05), (math.cos(q), math.sin(q), 0), "fer_rouille", 0.018)
    else:
        n = max(16, int(round(2 * PI * R / 0.19)))
        for i in range(n):
            a = 2 * PI * i / n
            j = m.r.uniform(-0.012, 0.012)
            m.tour([(R - 0.06 + j, -0.05), (R + j, -0.05), (R + j, h + m.r.uniform(-0.01, 0.02)), (R - 0.06 + j, h)], 1, mat, centre=(0, 0, z0), a0=a + 0.002, a1=a + 2 * PI / n - 0.002, var=0.24, biseau=0.004)
        f = 0.05
        while f < 0.97:
            z = z0 + f * h
            m.tour([(R + 0.012, 0), (R + 0.03, 0), (R + 0.03, 0.06), (R + 0.012, 0.06)], 48, "fer_rouille", centre=(0, 0, z), lisse=True)
            f += 0.09 + f * 0.2
    m.tour([(0, 0), (R - 0.03, 0), (R - 0.03, 0.06), (0, 0.06)], 32, "cypres_sombre", centre=(0, 0, z0))
    m.collision_points([(R * math.cos(2 * PI * k / 12), R * math.sin(2 * PI * k / 12), z) for k in range(12) for z in (z0, z0 + h)])


def cone(m, z0, R, h, toit):
    if toit == "tole":
        n = 24
        for i in range(n):
            a, b = 2 * PI * i / n, 2 * PI * (i + 1) / n + 0.02
            p = [V(R * math.cos(a), R * math.sin(a), z0), V(R * math.cos(b), R * math.sin(b), z0), V(0, 0, z0 + h + (i % 2) * 0.01)]
            up = V(0, 0, 0.02)
            m.piece(p + [q + up for q in p], [[0, 2, 1], [3, 4, 5], [0, 1, 4, 3], [1, 2, 5, 4], [2, 0, 3, 5]], "tole_rouillee" if m.r.random() < 0.45 else "tole_ondulee", biseau=0.0, var=0.18,
                    uv=((p[1] - p[0]).normalized(), (p[2] - (p[0] + p[1]) / 2).normalized(), p[0].copy()))
    else:
        rangs = int(h / 0.16) + 6
        for k in range(rangs):
            f0, f1 = k / rangs, min(1.0, (k + 1.25) / rangs)
            r0, r1 = R * (1 - f0), R * (1 - f1)
            n = max(5, int(2 * PI * r0 / 0.2))
            for i in range(n):
                a = 2 * PI * (i + 0.5 * (k % 2)) / n
                m.tour([(r0, f0 * h), (r0 + 0.025, f0 * h), (r1 + 0.008, f1 * h), (r1, f1 * h)], 1, "bardeau", centre=(0, 0, z0), a0=a + 0.01 / max(r0, .2), a1=a + 2 * PI / n - 0.006 / max(r0, .2), var=0.3, biseau=0.0)
    m.tour([(0, -0.05), (0.16, 0.0), (0.1, 0.18), (0.03, 0.22), (0, 0.45)], 12, "zinc", centre=(0, 0, z0 + h), lisse=True)


def reservoir(m, v):
    D, H = v["diametre"], v["hauteur"]
    R = D / 2
    mat = v["cuve"]
    if v["genre"] == "citerne":
        base = 0.45
        for k in range(12):
            a = 2 * PI * k / 12
            d = m.depuis()
            for i in range(int(base / 0.075)):
                m.boite(-0.11, 0.11, -0.16, 0.16, i * 0.075, i * 0.075 + 0.065, "brique", var=0.3, biseau=0.004)
            m.transforme(d, T((R - 0.15) * math.cos(a), (R - 0.15) * math.sin(a), 0, rz=a))
        m.boite(-R + 0.15, R - 0.15, -0.09, 0.09, base - 0.12, base, "cypres_sombre")
        h = max(1.0, H - base - 0.5)
        cuve(m, base, h, R, mat)
        cone(m, base + h + 0.02, R + 0.1, 0.45, v["toit"])
        m.tube([(R - 0.02, 0, base + 0.25), (R + 0.14, 0, base + 0.25), (R + 0.14, 0, base + 0.12)], 0.028, "laiton", 8)
        m.tube([(0, R + 0.06, base + h + 0.45), (0, R + 0.1, base + h - 0.1), (0, R + 0.1, base + h - 0.5)], 0.055, "zinc", 10)
        m.collision(-R, R, -R, R, 0, base)
        return
    hc = min(D * 0.75, H * 0.3)
    htoit = R * 0.55
    hs = H - hc - htoit - 0.45
    d0, d1 = R * 1.12, R * 0.82
    if v["support"] == "brique":
        n = 16
        for k in range(n):
            a = 2 * PI * (k + 0.5) / n
            d = m.depuis()
            m.boite(-PI * R / n * 1.02, PI * R / n * 1.02, -0.15, 0.15, 0, hs, "mur_brique", uv=plan(), fil=[0, 0, 1], biseau=0.0)
            m.transforme(d, T((R - 0.2) * math.sin(a), -(R - 0.2) * math.cos(a), 0, rz=a))
        m.collision(-R, R, -R, R, 0, hs)
        m.boite(-0.7, 0.7, -R - 0.02, -R + 0.2, 0, 2.1, "cypres_sombre")
        for f in (0.45, 0.75):
            m.boite(-0.4, 0.4, -R - 0.02, -R + 0.2, hs * f, hs * f + 1.1, "sombre", var=0.0)
            m.boite(-0.5, 0.5, -R - 0.09, -R + 0.1, hs * f - 0.14, hs * f, "mur_pierre", uv=plan())
    else:
        mm = "fer_rouille" if v["support"] == "fer" else "cypres_sombre"
        g, p = (0.09, 0.045) if v["support"] == "fer" else (0.18, 0.09)
        for sx in (-1, 1):
            for sy in (-1, 1):
                m.boite(sx * d0 - 0.4, sx * d0 + 0.4, sy * d0 - 0.4, sy * d0 + 0.4, 0, 0.35, "mur_pierre", uv=plan(), biseau=0.03)
                m.collision_points([(sx * d0 - 0.15, sy * d0 - 0.15, 0), (sx * d0 + 0.15, sy * d0 + 0.15, 0), (sx * d0 + 0.15, sy * d0 - 0.15, 0), (sx * d0 - 0.15, sy * d0 + 0.15, 0),
                                    (sx * d1 - 0.15, sy * d1 - 0.15, hs), (sx * d1 + 0.15, sy * d1 + 0.15, hs)])
        bati_treillis(m, 0, 0, 0.3, hs, d0, d1, max(2, int(hs / 4.0)), mm, g, p)
        m.tube([(0, 0, 0), (0, 0, hs)], 0.14, "fer_rouille", 12)
    for i in range(7):                                                  # solives du plancher de la cuve
        x = -R + 0.1 + i * (D - 0.2) / 6
        w = math.sqrt(max(0.05, (R + 0.35) ** 2 - x * x))
        m.boite(x - 0.09, x + 0.09, -w, w, hs, hs + 0.22, "cypres_sombre", fil=[0, 1, 0])
    for k in range(20):                                                 # passerelle et rambarde
        a0, a1 = 2 * PI * k / 20, 2 * PI * (k + 1) / 20
        m.tour([(R - 0.05, hs + 0.22), (R + 0.62, hs + 0.22), (R + 0.62, hs + 0.29), (R - 0.05, hs + 0.29)], 2, "cypres", a0=a0 + 0.006, a1=a1 - 0.006, var=0.25)
        q = (R + 0.56)
        m.tube([(q * math.cos(a0), q * math.sin(a0), hs + 0.29), (q * math.cos(a0), q * math.sin(a0), hs + 1.25)], 0.025, "fer_rouille", 6)
        m.tube([(q * math.cos(a0), q * math.sin(a0), hs + 1.22), (q * math.cos(a1), q * math.sin(a1), hs + 1.22)], 0.028, "fer_rouille", 6)
    cuve(m, hs + 0.29, hc, R, mat)
    cone(m, hs + 0.31 + hc, R + 0.25, htoit, v["toit"])
    echelle_(m, (0, -R - 0.75, 0), (0, -R - 0.75, hs + 1.2), 0.45, "fer_rouille")
    echelle_(m, (R * 0.15, -R - 0.09, hs + 0.29), (R * 0.15, -R - 0.09, hs + hc + 0.5), 0.4, "fer_rouille")


GAB_RESERVOIR = Gabarit("reservoir", "Château d'eau sur pylône, ou citerne de bois près d'une maison",
    dict(genre=choix("chateau_eau", ["chateau_eau", "citerne"], "château d'eau haut, ou citerne posée au sol"),
         diametre=nombre(6.5, 1.4, 8.0, "de la cuve, en m (citerne : 1,4 à 3,5)"), hauteur=nombre(18.0, 2.0, 22.0, "hauteur totale, en m (citerne : 2 à 4,5)"),
         cuve=choix("cypres", BOIS + ["tole"], "douves de bois ou tôle rivetée"), support=choix("bois", ["bois", "fer", "brique"], "pylône de bois ou de fer, ou tour de brique (château d'eau)"),
         toit=choix("tole", TOITS, "couvercle conique")),
    90000, False, reservoir_dims, reservoir)


# ------------------------------------------------------------------ cheminée d'usine
def cheminee_dims(v):
    c = max(v["diametre"] * 1.35, 2.8 if v["fourneau"] else 0)
    return (c, c + (1.3 if v["fourneau"] else 0), v["hauteur"])


def fut(m, z0, z1, r0, r1, n, mat, ep=0.3):
    m.tour([(r0 - ep, z0), (r0, z0), (r1, z1), (r1 - ep * 0.7, z1)], n, mat, uv="cyl_z", fil=(0, 0, 1), biseau=0.0, lisse=n > 12, var=0.04)


def cheminee_usine(m, v):
    H, D, mat = v["hauteur"], v["diametre"], "mur_brique_sombre" if v["brique"] == "sombre" else "mur_brique"
    R = D / 2
    n = 8 if v["section"] == "octogonale" else 28
    r1 = R * 0.66
    hb = min(3.2, H * 0.14)
    c = R * 1.12
    debut, nc = m.depuis(), len(m.colliders)
    m.boite(-c, c, -c, c, 0, hb, mat, uv=plan(), fil=[0, 0, 1], biseau=0.0)
    for z, s in ((0.0, 0.14), (hb - 0.3, 0.08), (hb - 0.15, 0.15)):
        m.boite(-c - s, c + s, -c - s, c + s, z, z + 0.15, "mur_pierre" if z == 0 else "mur_brique_sombre", uv=plan(), biseau=0.0)
    rr_ = lambda z: R + (r1 - R) * (z - hb) / (H - hb)
    zs = [hb, hb + (H - hb) * 0.45, H - (H - hb) * 0.14, H]
    fut(m, zs[0], zs[1], rr_(zs[0]), rr_(zs[1]), n, mat)
    fut(m, zs[1], zs[2], rr_(zs[1]), rr_(zs[2]), n, mat)
    fut(m, zs[2], zs[3], rr_(zs[2]), rr_(zs[3]), n, "mur_brique_sombre")
    for z, s in ((H - 0.95, 0.1), (H - 0.8, 0.18), (H - 0.18, 0.12)):
        m.tour([(rr_(z) - 0.05, z), (rr_(z) + s, z), (rr_(z + 0.14) + s, z + 0.14), (rr_(z + 0.14) - 0.05, z + 0.14)], n, "mur_brique_sombre", uv="cyl_z", biseau=0.0, fil=(0, 0, 1))
    z = hb + 1.0
    while z < H - 1.4:
        m.tour([(rr_(z) - 0.02, z), (rr_(z) + 0.022, z), (rr_(z + 0.1) + 0.022, z + 0.1), (rr_(z + 0.1) - 0.02, z + 0.1)], n, "fer_rouille", lisse=n > 12)
        z += max(2.2, H / 9)
    for k in range(int((H - 1) / 0.45)):                               # échelons
        z = 0.6 + k * 0.45
        y = -(c + 0.02) if z < hb else -(rr_(z) * (math.cos(PI / n) if n == 8 else 1.0) + 0.02)
        m.tube([(-0.18, y, z), (-0.18, y - 0.13, z), (0.18, y - 0.13, z), (0.18, y, z)], 0.014, "fer_rouille", 5, lisse=False)
    m.collision(-c, c, -c, c, 0, hb)
    m.collision_points([(rr_(z) * math.cos(2 * PI * k / 10), rr_(z) * math.sin(2 * PI * k / 10), z) for k in range(10) for z in (hb, H)])
    front = 0.0
    if v["fourneau"]:
        y0 = -c - 1.3
        m.boite(-1.3, 1.3, y0, -c, 0, 1.7, "mur_brique", uv=plan(), fil=[0, 0, 1], biseau=0.0)
        m.boite(-1.4, 1.4, y0 - 0.1, -c, 1.7, 1.86, "mur_pierre", uv=plan(), biseau=0.01)
        for x in (-0.55, 0.55):
            m.boite(x - 0.38, x + 0.38, y0 - 0.02, y0 + 0.05, 0.45, 1.15, "sombre", var=0.0)
            m.boite(x - 0.36, x + 0.36, y0 - 0.06, y0 - 0.021, 0.47, 1.13, "fer", biseau=0.01)
            m.boite(x - 0.05, x + 0.05, y0 - 0.09, y0 - 0.061, 0.74, 0.86, "fer_rouille")
        m.collision(-1.3, 1.3, y0, -c, 0, 1.86)
        front = 1.3
    place(m, debut, nc, T(0, front / 2, 0))


GAB_CHEMINEE = Gabarit("cheminee", "Cheminée d'usine en brique (sucrerie, filature, chaudières)",
    dict(hauteur=nombre(28.0, 8.0, 34.0, "en m"), diametre=nombre(3.0, 1.5, 4.0, "au pied, en m"), section=choix("ronde", ["ronde", "octogonale"], "forme du fût"),
         brique=choix("rouge", ["rouge", "sombre"], "teinte de la brique"), fourneau=oui(False, "massif de chaudière à portes de fonte au pied")),
    40000, False, cheminee_dims, cheminee_usine)


# ------------------------------------------------------------------ phare
def phare_dims(v):
    c = v["diametre"] * 1.08
    return (c, c, v["hauteur"])


def phare(m, v):
    H, D = v["hauteur"], v["diametre"]
    R = D / 2
    r1 = R * 0.62
    hf = H - 3.4                                                      # sommet du fût
    a, b = ("mur_brique_blanche", "mur_brique_sombre") if v["peinture"] == "bandes" else (("mur_brique_blanche",) * 2 if v["peinture"] == "blanc" else ("mur_brique",) * 2)
    rr_ = lambda z: R + (r1 - R) * z / hf
    m.tour([(0, 0), (R + 0.22, 0), (R + 0.2, 0.5), (0, 0.5)], 32, "mur_pierre", uv="cyl_z", lisse=True, biseau=0.0)
    n = max(2, int(round(hf / 3.6)))
    for i in range(n):
        z0, z1 = 0.5 + i * (hf - 0.5) / n, 0.5 + (i + 1) * (hf - 0.5) / n
        m.tour([(rr_(z0) - 0.3, z0), (rr_(z0), z0), (rr_(z1), z1), (rr_(z1) - 0.3, z1)], 32, a if i % 2 == 0 else b, uv="cyl_z", lisse=True, biseau=0.0, fil=(0, 0, 1), var=0.03)
    m.collision_points([(rr_(z) * math.cos(2 * PI * k / 12), rr_(z) * math.sin(2 * PI * k / 12), z) for k in range(12) for z in (0, hf)])
    d = m.depuis()
    m.boite(-0.62, 0.62, -0.1, 0.25, 0.5, 2.75, "mur_pierre", uv=plan(), biseau=0.02)
    m.boite(-0.45, 0.45, -0.13, -0.09, 0.5, 2.5, "cypres_sombre")
    for z in (0.9, 1.6, 2.2):
        m.boite(-0.43, 0.43, -0.16, -0.131, z, z + 0.09, "fer_rouille")
    m.boite(-0.8, 0.8, -0.62, 0.0, 0.0, 0.25, "mur_pierre", uv=plan(), biseau=0.02)
    m.boite(-0.7, 0.7, -0.34, 0.0, 0.251, 0.5, "mur_pierre", uv=plan(), biseau=0.02)
    m.transforme(d, T(0, -rr_(1.2) + 0.03, 0))
    for i in range(1, n):
        z = 0.5 + (i + 0.35) * (hf - 0.5) / n
        ang = (i % 4) * PI / 2
        d = m.depuis()
        m.boite(-0.24, 0.24, -0.03, 0.2, z, z + 0.8, "sombre", var=0.0)
        m.boite(-0.02, 0.02, -0.06, -0.031, z + 0.02, z + 0.78, "peint_blanc")
        m.boite(-0.24, 0.24, -0.06, -0.031, z + 0.38, z + 0.42, "peint_blanc")
        for x0, x1, z0, z1 in ((-0.34, -0.24, z - 0.02, z + 0.82), (0.24, 0.34, z - 0.02, z + 0.82), (-0.38, 0.38, z + 0.82, z + 0.95), (-0.38, 0.38, z - 0.14, z - 0.02)):
            m.boite(x0, x1, -0.09, 0.1, z0, z1, "mur_pierre", uv=plan(), biseau=0.01)
        m.transforme(d, T(0, 0, 0, rz=ang) @ T(0, -rr_(z + 0.4) + 0.02, 0))
    m.tour([(r1 - 0.1, hf - 0.3), (r1 + 0.15, hf - 0.3), (r1 + 0.75, hf), (r1 + 0.75, hf + 0.16), (0, hf + 0.16), (0, hf), (r1 - 0.1, hf)], 32, "mur_pierre", uv="cyl_z", lisse=True, biseau=0.0)
    q = r1 + 0.66
    for k in range(20):
        a0, a1 = 2 * PI * k / 20, 2 * PI * (k + 1) / 20
        p0, p1 = (q * math.cos(a0), q * math.sin(a0)), (q * math.cos(a1), q * math.sin(a1))
        m.tube([(*p0, hf + 0.16), (*p0, hf + 1.15)], 0.022, "fer", 6)
        for z in (0.65, 1.12):
            m.tube([(*p0, hf + z), (*p1, hf + z)], 0.022, "fer", 6)
    rl = r1 * 0.85
    m.tour([(rl - 0.08, 0.16), (rl, 0.16), (rl, 0.75), (rl - 0.08, 0.75)], 16, "fer", centre=(0, 0, hf))
    for k in range(12):
        a0 = 2 * PI * k / 12
        m.tube([(rl * math.cos(a0), rl * math.sin(a0), hf + 0.75), (rl * math.cos(a0), rl * math.sin(a0), hf + 2.2)], 0.03, "fer", 6)
    m.tour([(rl - 0.02, 0.76), (rl - 0.01, 0.76), (rl - 0.01, 2.2), (rl - 0.02, 2.2)], 12, "verre", centre=(0, 0, hf), var=0.0)
    m.tour([(0, 0.2), (0.12, 0.2), (0.12, 1.0), (0.34, 1.15), (0.42, 1.5), (0.34, 1.85), (0.1, 1.98), (0, 2.0)], 16, "verre_ambre", centre=(0, 0, hf), var=0.0)
    m.tour([(0, 2.2), (rl + 0.3, 2.2), (rl + 0.25, 2.34), (rl * 0.75, 2.75), (rl * 0.3, 2.98), (0, 3.02)], 16, "zinc", centre=(0, 0, hf))
    m.tour([(0, 2.95), (0.16, 3.0), (0.2, 3.14), (0.1, 3.24), (0.03, 3.26), (0.02, 3.4), (0, 3.4)], 12, "laiton", centre=(0, 0, hf), lisse=True)
    m.collision_points([((r1 + 0.75) * math.cos(2 * PI * k / 10), (r1 + 0.75) * math.sin(2 * PI * k / 10), z) for k in range(10) for z in (hf, hf + 2.3)])


GAB_PHARE = Gabarit("phare", "Phare de brique à galerie et lanterne vitrée",
    dict(hauteur=nombre(20.0, 12.0, 26.0, "en m"), diametre=nombre(6.0, 3.5, 7.0, "au pied, en m"),
         peinture=choix("blanc", ["blanc", "bandes", "brique"], "blanc, à bandes sombres et blanches, ou brique nue")),
    40000, False, phare_dims, phare)


# ------------------------------------------------------------------ ruine
def ruine_dims(v):
    return (v["largeur"] + 0.8, v["profondeur"] + 0.8, None)


def ruine(m, v):
    W, D, H = v["largeur"], v["profondeur"], v["hauteur"]
    mat = "mur_brique" if v["materiau"] == "brique" else "mur_pierre"
    bloc = "brique" if v["materiau"] == "brique" else "pierre"
    ep = 0.42
    pas = 0.215 if bloc == "brique" else 0.38
    assise = 0.075 if bloc == "brique" else 0.2

    def pan_casse(a, b, y, hauteur, ouvertures, M):
        d, nc = m.depuis(), len(m.colliders)
        n = max(2, int(round((b - a) / pas)))
        h = m.r.uniform(0.5, 1.0) * hauteur
        u = a
        sommets = []
        for i in range(n):
            h = max(0.15, min(hauteur, h + m.r.uniform(-0.22, 0.22) * hauteur))
            sommets.append(round(h / assise) * assise)
        coupes = [a + (b - a) * i / n for i in range(n + 1)]
        for i in range(n):
            x0, x1 = coupes[i], coupes[i + 1]
            top = sommets[i]
            xm = (x0 + x1) / 2
            trous = [(z0, z1) for c, lg, z0, z1 in ouvertures if c - lg / 2 < xm < c + lg / 2]
            z = 0.0
            for z0, z1 in trous + [(top, top)]:
                zz = min(z0, top)
                if zz - z > 0.03:
                    m.boite(x0, x1, -ep / 2, ep / 2, z, zz, mat, uv=plan(), fil=[0, 0, 1], var=0.05, biseau=0.0)
                z = max(z, z1)
            for k in range(2):                                        # briques ou pierres découvertes au sommet
                if m.r.random() < 0.65 and top > 0.2 and not any(z0 < top < z1 + 0.1 for z0, z1 in trous):
                    yy = m.r.uniform(-ep / 2, ep / 2 - 0.11)
                    m.boite(x0 + 0.004, x0 + (x1 - x0) * m.r.uniform(.5, .98), yy, yy + 0.11, top + k * assise * 0.98, top + k * assise * 0.98 + assise - 0.012, bloc, var=0.35, biseau=0.006)
            m.collision(x0, x1, -ep / 2, ep / 2, 0, top) if i % 3 == 0 else None
        for c, lg, z0, z1 in ouvertures:
            m.boite(c - lg / 2 - 0.12, c + lg / 2 + 0.12, -ep / 2 - 0.04, ep / 2 + 0.04, max(0, z0 - 0.12), z0 + 0.0, "mur_pierre", uv=plan(), biseau=0.02) if z0 > 0.2 else None
        place(m, d, nc, M)

    hx, hy = W / 2, D / 2
    pan_casse(-hx, hx, 0, H, [(-W * 0.25, 1.0, 0.9, min(H, 2.1)), (W * 0.22, 1.0, 0.9, min(H, 2.1))], T(0, hy, 0))
    pan_casse(-hy + ep / 2, hy - ep / 2, 0, H * 0.85, [(0.0, 0.9, 0.9, 2.0)], T(-hx + ep / 2, 0, 0, rz=PI / 2))
    pan_casse(-hy + ep / 2, hy - ep / 2, 0, H * 0.55, [], T(hx - ep / 2, 0, 0, rz=PI / 2))
    pan_casse(-hx, hx, 0, H * 0.45, [(0.0, 1.4, 0.0, H)], T(0, -hy, 0))
    for _ in range(int(v["gravats"] * W * D / 10)):                     # éboulis au pied des murs
        cote = m.r.randrange(4)
        t = m.r.random()
        ecart = abs(m.r.gauss(0, 0.55))
        x, y = ((-hx + t * W, hy - ecart), (-hx + ecart, -hy + t * D), (hx - ecart, -hy + t * D), (-hx + t * W, -hy + ecart * (1 if m.r.random() < 0.7 else -0.5)))[cote]
        if bloc == "brique":
            d = m.depuis()
            m.boite(-0.105, 0.105, -0.05, 0.05, -0.032, 0.033, "brique", var=0.4, biseau=0.006)
            m.transforme(d, T(x, y, 0.075 + max(0, 0.18 - ecart * 0.2) * m.r.random(), rz=m.r.uniform(0, PI), rx=m.r.uniform(-0.5, 0.5)))
        else:
            s = m.r.uniform(0.07, 0.2)
            m.pierre((x, y, s * 0.8), (s, s * 0.8, s * 0.65), "pierre", cap=m.r.uniform(0, PI), var=0.3)
    if v["colonnes"]:
        for i, x in enumerate((-W * 0.33, -W * 0.11, W * 0.11, W * 0.33)):
            h = H * (1.15 if i in (1,) else m.r.uniform(0.25, 0.85))
            y = -hy - 0.0 + 1.1
            m.boite(x - 0.34, x + 0.34, y - 0.34, y + 0.34, 0, 0.22, "mur_pierre", uv=plan(), biseau=0.03)
            z = 0.22
            while z < h:
                dz = min(0.55, h - z + 0.1)
                m.tour([(0, 0), (0.24, 0), (0.235, dz - 0.012), (0, dz - 0.012 + m.r.uniform(-.02, .02))], 18, "pierre", centre=(x + m.r.uniform(-.015, .015), y, z), lisse=True, biseau=0.012, var=0.2)
                z += dz
            m.collision(x - 0.25, x + 0.25, y - 0.25, y + 0.25, 0, h)
        d = m.depuis()
        m.tour([(0, 0), (0.23, 0), (0.23, 0.6), (0, 0.6)], 18, "pierre", axe="x", lisse=True, biseau=0.015)
        m.transforme(d, T(W * 0.2, -hy + 0.2, 0.22, rz=0.7))
    if v["arche"]:
        R, z0 = 0.9, max(1.2, H * 0.6)
        x = 0.0
        d = m.depuis()
        for sx in (-1, 1):
            m.boite(sx * R - 0.22, sx * R + 0.22, -0.22, 0.22, 0, z0, mat, uv=plan(), fil=[0, 0, 1], biseau=0.0)
        for k in range(13):
            a0, a1 = PI * k / 13 + 0.008, PI * (k + 1) / 13 - 0.008
            pts = [(r * math.cos(a), z0 + r * math.sin(a)) for r, a in ((R - 0.22, a0), (R + 0.24, a0), (R + 0.24, a1), (R - 0.22, a1))]
            m.prisme(pts, -0.22, 0.22, "xz", "mur_pierre", uv=plan(), biseau=0.015, var=0.25)
        m.transforme(d, T(x, -hy, 0))
        for sx in (-1, 1):
            m.collision(sx * R - 0.22, sx * R + 0.22, -hy - 0.22, -hy + 0.22, 0, z0 + R)
    if v["marches"]:
        for i in range(3):
            m.boite(-1.6 + i * 0.05, 1.6 - i * 0.12, -hy - 1.0 + i * 0.32, -hy - 0.25, i * 0.17, (i + 1) * 0.17, "mur_pierre", uv=plan(), biseau=0.03)


GAB_RUINE = Gabarit("ruine", "Ruine : pans de murs brisés, éboulis ; colonnes, arche et marches en option",
    dict(largeur=nombre(9.0, 4.0, 16.0, "en m"), profondeur=nombre(7.0, 3.0, 12.0, "en m"), hauteur=nombre(2.6, 1.2, 5.0, "des pans les plus hauts, en m"),
         materiau=choix("brique", ["brique", "pierre"], "murs"), gravats=entier(40, 5, 80, "densité des éboulis"),
         colonnes=oui(False, "colonnes brisées"), arche=oui(False, "arche restée debout devant"), marches=oui(False, "perron de pierre")),
    90000, False, ruine_dims, ruine)


# ------------------------------------------------------------------ tente
def tente_dims(v):
    return (v["longueur"] + 1.0, v["largeur"] + 1.4, v["hauteur"] + 0.15)


def tente(m, v):
    L, W, H, toile, g = v["longueur"], v["largeur"], v["hauteur"], v["toile"], v["genre"]
    hx, hy = L / 2, W / 2
    he = H * 0.5 if g == "mur" else 0.03
    nx = 8

    def toit_toile(sy):
        sections = []
        for i in range(nx + 1):
            x = -hx - 0.08 + (L + 0.16) * i / nx
            creux = 0.05 * math.sin(i / nx * PI * 2) ** 2 + m.r.uniform(-0.008, 0.008)
            prof = []
            for k in range(6):
                t = k / 5
                y = sy * (hy + (0.1 if g == "mur" else 0.0)) * (1 - t)
                z = he + (H - he) * t - (0.06 if g == "mur" else 0.03) * math.sin(PI * t) - creux * math.sin(PI * t)
                prof.append((x, y, z))
            sections.append(prof + [(a, b, c - 0.01) for a, b, c in reversed(prof)])
        m.loft(sections, toile, lisse=True, biseau=0.0, var=0.04, fil=(0, 1, 0))
        for i in range(1, nx):                                         # coutures des lés et ourlet
            if i % 2 == 0:
                m.tube([V(*p) + V(0, 0, 0.004) for p in sections[i][:6]], 0.007, toile, 5, var=0.35)
        m.tube([V(*sec[0]) for sec in sections], 0.013, toile, 5, var=0.3)
    toit_toile(-1), toit_toile(1)
    if g == "mur":
        for sy in (-1, 1):
            n = 10
            sections = []
            for i in range(n + 1):
                x = -hx + L * i / n
                b = m.r.uniform(-0.025, 0.025) + 0.03 * math.sin(i * 2.2)
                sections.append([(x, sy * (hy + b), 0.02), (x, sy * hy, he - 0.04), (x, sy * (hy - 0.01), he - 0.04), (x, sy * (hy + b - 0.01), 0.02)])
            m.loft(sections, toile, lisse=True, biseau=0.0, var=0.05, fil=(1, 0, 0))

    def pignon(sx, ouvert):
        x = sx * hx
        base = [(-hy, 0.02), (-hy, he - 0.03), (0, H - 0.05), (hy, he - 0.03), (hy, 0.02)] if g == "mur" else [(-hy + 0.05, 0.02), (0, H - 0.05), (hy - 0.05, 0.02)]
        if not ouvert:
            m.prisme(base, x - 0.006, x + 0.006, "yz", toile, fil=(0, 0, 1), biseau=0.0)
            return
        for s in (-1, 1):                                             # pans relevés de l'entrée
            d0, d1 = s * hy * 0.96, s * min(0.55, hy * 0.45)
            pts = [(d0, 0.02), (s * hy * 0.96, he - 0.03 if g == "mur" else 0.06), (0, H - 0.05), (d1 * 0.55, H * 0.62), (d1 * 1.2, 0.02)]
            m.prisme(pts, x - 0.006, x + 0.006, "yz", toile, fil=(0, 0, 1), biseau=0.0)
    pignon(-1, False) if g != "bache" else None
    pignon(1, v["ouverte"]) if g != "bache" else None
    mats = [-hx + 0.04, hx - 0.04]
    for x in mats:
        m.tube([(x, 0, 0), (x, 0, H + 0.12)], 0.035, "pin", 8)
    m.tube([(-hx - 0.1, 0, H - 0.03), (hx + 0.1, 0, H - 0.03)], 0.03, "pin", 8)
    for x in (-hx - 0.02, hx + 0.02):                                   # haubans et piquets
        for sy in (-1, 1):
            py, px = sy * (hy + 0.65), x + (0.45 if x > 0 else -0.45)
            a = (x, sy * (hy + 0.08) if g == "mur" else sy * hy * 0.5, he if g == "mur" else H * 0.5)
            m.tube([a, (px, py, 0.14)], 0.008, "corde", 5)
            m.tube([(px, py, -0.0), (px - sy * 0.0, py + sy * 0.05, 0.2)], 0.022, "cypres", 6)
    if g == "bache":
        for sx in (-1, 1):
            for sy in (-1, 1):
                m.tube([(sx * hx, sy * hy, 0), (sx * hx, sy * hy, he + 0.02)], 0.03, "pin", 8)
    d = m.depuis()
    if v["ouverte"]:
        m.boite(-L * 0.28, L * 0.28, -0.34, 0.34, 0.28, 0.34, "toile_bleue" if m.r.random() < 0.5 else "toile_rayee", biseau=0.025)
        for sx in (-1, 1):
            for sy in (-1, 1):
                m.tube([(sx * L * 0.25, sy * 0.3, 0), (sx * L * 0.25, -sy * 0.3, 0.29)], 0.02, "cypres", 6)
        m.boite(-L * 0.28 + 0.05, -L * 0.28 + 0.4, -0.25, 0.25, 0.341, 0.43, "toile_blanche", biseau=0.04)
        m.transforme(d, T(-L * 0.05, hy * 0.45, 0))
    m.collision_points([(x, y, z) for x in (-hx, hx) for y, z in ((-hy, 0), (hy, 0), (-hy, he), (hy, he), (0, H))])


GAB_TENTE = Gabarit("tente", "Tente de toile : à parois, canadienne, ou simple bâche tendue",
    dict(genre=choix("mur", ["mur", "canadienne", "bache"], "tente à parois droites, tente en V, ou bâche sur piquets (réglée par hauteur)"),
         longueur=nombre(5.0, 2.0, 7.0, "en m"), largeur=nombre(3.6, 1.5, 5.0, "en m"), hauteur=nombre(2.6, 1.2, 3.2, "au faîte, en m"),
         toile=choix("toile", ["toile", "toile_blanche", "toile_noire"], "toile écrue, blanche ou goudronnée"), ouverte=oui(True, "entrée relevée, lit de camp dedans")),
    12000, False, tente_dims, tente)


FAMILLES = [GAB_TABLIER, GAB_QUAI, GAB_VOIE, GAB_PYLONE, GAB_RESERVOIR, GAB_CHEMINEE, GAB_PHARE, GAB_RUINE, GAB_TENTE]
