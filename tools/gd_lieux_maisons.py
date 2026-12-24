"""Six maisons de plus, avec jardins : shotgun, shotgun double, double galerie, créole, néo-classique, néo-gothique.
Toutes inventées. Façade sur la rue en y = 0 du lot, regard vers -y ; lots de 27 m de profondeur."""
from gd_lieux_base import *  # noqa: F403

PROF = 27.0


# ------------------------------------------------------------------ pièces de maison
class Maison:
    def __init__(s, lot_, seed):
        s.lot, s.g, s.B, s.T = lot_, random.Random(seed), Bois(), Bois()

    def parois(s, x0, x1, y0, y1):
        """Les quatre murs : (pièce, longueur) ; -y local = dehors."""
        C = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        return [(paroi(p, q), math.dist(p, q)) for p, q in zip(C, C[1:] + C[:1])]

    def fin(s):
        sortie(s.lot, "gd_" + s.lot + "_bati", s.B)
        sortie(s.lot, "gd_" + s.lot + "_vegetation", s.T)


def bardage(S, L, z0, z1, mat):
    for z in np.arange(z0 + .1, z1, .19):
        S.poutre((0, -.012, z), (L, -.012, z), .022, .17, mat, roulis=.08)
    for x in (.04, L - .04):
        S.boite((x - .09, -.07, z0), (x + .09, .02, z1), BOISERIE)


def chaines(S, L, z0, z1, mat):
    """Chaînes d'angle en pierre."""
    for k, z in enumerate(np.arange(z0, z1 - .3, .36)):
        l = .5 if k % 2 else .34
        for a, b in ((0, l), (L - l, L)):
            S.boite((a - .03, -.05, z + .02), (b + .03, .02, z + .34), mat)


def baie(S, g, x, z, w, h, volet, lum=None, arc=False):
    fenetre(S, g, x, -.08, z, w, h, volet, g.random() < .3 if lum is None else lum, arc)


def huis(S, x, z, volet, w=1.2, h=2.7, mat=None):
    porte(S, x, -.06, z, volet, w, h)
    battant(S, x - w / 2, -.05, z, w, h - .03, 0., CERISIER if mat is None else mat, VERRE_PORTE)


VERRE_PORTE = True


def cotes(M, x0, x1, y0, y1, etages, volet, mat_clin=None, z_bas=0., z_haut=4.):
    """Fenêtres des pignons et de l'arrière, bardage."""
    P = M.parois(x0, x1, y0, y1)
    for i, (S, L) in enumerate(P):
        if mat_clin is not None:
            bardage(S, L, z_bas, z_haut, mat_clin)
        if i:
            n = max(1, int(L / 3.6))
            for z, h in etages:
                for k in range(n):
                    baie(S, M.g, L * (k + .5) / n, z, .9, h, volet)
        ajoute(M.B, S)


def socle(M, x0, x1, y0, y1, h, mat=BRIQUE):
    """Vide sanitaire : piles de brique et treillis."""
    B = M.B
    monde(B, (x0 + .1, y0 + .1, 0), (x1 - .1, y1 - .1, h), NOIR)
    for S, L in M.parois(x0, x1, y0, y1):
        for x in np.linspace(.25, L - .25, int(L / 2.3) + 2):
            monde(S, (x - .25, -.04, 0), (x + .25, .3, h - .1), mat)
        for x in np.arange(.1, L - h, .16):
            S.poutre((x, .04, .04), (x + h - .14, .04, h - .1), .03, .012, BOISERIE)
            S.poutre((x + h - .14, .05, .04), (x, .05, h - .1), .03, .012, BOISERIE)
        S.boite((-.05, -.08, h - .12), (L + .05, .2, h + .02), BOISERIE)
        ajoute(B, S)


def perron(M, cx, y_haut, z1, larg=1.8, mat=BOISERIE):
    n = max(2, int(round((z1 - .02) / .17)))
    y_bas = y_haut - .3 * n
    escalier(M.B, M.lot, cx - larg / 2, cx + larg / 2, y_bas, y_haut, .02, z1, mat)
    for s in (-1, 1):
        x = cx + s * (larg / 2 + .08)
        M.B.poutre((x, y_bas + .15, 1.0), (x, y_haut, z1 + .92), .08, .06, BOISERIE)
        M.B.boite((x - .09, y_bas + .06, 0), (x + .09, y_bas + .24, 1.08), BOISERIE)
        for k in range(1, n):
            y = y_bas + .3 * k + .15
            M.B.tube([(x, y, z1 * (k + 1) / n - .05), (x, y, z1 * (k + 1) / n + .86)], .02, BOISERIE, 6)
        for k in range(int(z1 * 3)):
            pot(M.T, M.g, x + s * .35, y_bas + .3 + .55 * k, .02, .16, .28) if k == 0 else None
    return y_bas


def pignon(B, x0, x1, y0, y1, z, h, mat, mur_mat, deb=.45, dentelure=True):
    """Toit à deux pentes, faîtage le long de y, pignon sur rue orné."""
    cx = (x0 + x1) / 2
    w = (x1 - x0) / 2
    zb = z - deb * h / w
    for s in (-1, 1):
        a = cx + s * (w + deb)
        P = [(a, y0 - deb, zb), (cx, y0 - deb, z + h), (cx, y1 + deb, z + h), (a, y1 + deb, zb)]
        pan(B, P[::-s], mat)
        pan(B, [(p[0], p[1], p[2] - .09) for p in P][::s], BOISERIE)
    for y, o in ((y0, 1), (y1, -1)):
        pan(B, [(x0, y, z), (x1, y, z), (cx, y, z + h)][::o], mur_mat)
    B.tube([(cx, y0 - deb, z + h + .02), (cx, y1 + deb, z + h + .02)], .06, FER, 6)
    for s in (-1, 1):
        a = np.array((cx + s * (w + deb), y0 - deb - .03, zb))
        b = np.array((cx, y0 - deb - .03, z + h))
        B.poutre(a, b, .09, .2, BOISERIE)
        if dentelure:
            n = int(np.linalg.norm(b - a) / .3)
            for k in range(1, n):
                p = a + (b - a) * k / n
                anneau(B, (p[0], p[1], p[2] - .22), .10, BOISERIE, .022, 8)
                B.tourne(p[0], p[1], [(p[2] - .46, .004), (p[2] - .40, .035), (p[2] - .33, .015)], BOISERIE, 6)
    B.tourne(cx, y0 - deb, [(z + h - .55, .004), (z + h - .45, .07), (z + h - .2, .04), (z + h + .2, .07), (z + h + .35, .03), (z + h + .95, .004)], BOISERIE, 8)


def poteau(B, x, y, z0, z1, r=.07):
    B.boite((x - r, y - r, z0), (x + r, y + r, z0 + .8), BOISERIE)
    B.tourne(x, y, [(z0 + .8, r * .9), (z0 + .9, r * .55), (z0 + 1.2, r), (z1 - .75, r * .6), (z1 - .6, r * .9), (z1 - .5, r * .6)], BOISERIE, 12)
    B.boite((x - r, y - r, z1 - .5), (x + r, y + r, z1), BOISERIE)


def frise(B, x0, x1, y, z):
    B.boite((x0, y - .04, z - .05), (x1, y + .04, z + .02), BOISERIE), B.boite((x0, y - .03, z - .34), (x1, y + .03, z - .30), BOISERIE)
    for x in np.arange(x0 + .08, x1 - .04, .13):
        B.tourne(x, y, [(z - .30, .014), (z - .2, .028), (z - .12, .012), (z - .05, .02)], BOISERIE, 6)


def haie_boites(M, x0, x1, y, h=.55):
    haie(M.T, M.g, x0, x1, y, h, .5)


def magnolia(M, x, y, h=5.0):
    T, g = M.T, M.g
    T.tube([(x, y, 0), (x + .1, y, h * .35), (x, y + .1, h * .7)], [.16, .11, .05], ECORCE, 10)
    for k in range(14):
        a, r = k * 2.4, g.uniform(.3, 1.3)
        c = (x + r * math.cos(a), y + r * math.sin(a), h * g.uniform(.45, .95))
        T.tube([(x, y, c[2] - .7), c], [.04, .012], ECORCE, 5)
        feuillage(T, g, c, (.6, .6, .45), 190, [MAGNOLIA], (.10, .18))
        if g.random() < .5:
            feuillage(T, g, (c[0], c[1] - .3, c[2] + .3), (.09, .09, .07), 16, [FL_BLANC], (.08, .13))
    solide(M.lot, (x - .2, y - .2, 0), (x + .2, y + .2, 3.))


def parcelle(M, L, G, porte_x, cloture, y_allee):
    """Sol, clôtures, allée, plantations. cloture : « fer », « piquets », « briques »."""
    B, T, g, lot_ = M.B, M.T, M.g, M.lot
    monde(B, (-L / 2, 0, -.2), (L / 2, PROF, .02), HERBE)
    monde(B, (porte_x - .75, -.05, -.01), (porte_x + .75, y_allee, .032), PAVE if cloture != "piquets" else DALLE)
    for s in (-1, 1):
        monde(B, (porte_x + s * .75 - .07, 0, 0), (porte_x + s * .75 + .07, y_allee, .085), BRIQUE)
    for a, b in ((-L / 2, porte_x - .9), (porte_x + .9, L / 2)):
        if b - a < .3:
            continue
        if cloture == "fer":
            grille(B, g, (a, .05), (b, .05), 1.35, .28)
        elif cloture == "briques":
            monde(B, (a, -.14, -.05), (b, .2, .8), VIEILLE_BRIQUE)
            B.boite((a, -.18, .8), (b, .24, .88), PIERRE)
            grille(B, g, (a, .03), (b, .03), 1.65, 0)
            for x in np.arange(a, b + .01, (b - a) / max(1, int((b - a) / 2.6))):
                monde(B, (x - .2, -.2, 0), (x + .2, .26, 1.75), VIEILLE_BRIQUE)
                B.boite((x - .26, -.26, 1.75), (x + .26, .32, 1.86), PIERRE)
        else:
            for zz in (.3, .75):
                B.poutre((a, .08, zz), (b, .08, zz), .04, .08, BOISERIE)
            for x in np.arange(a + .06, b, .13):
                h = .98 + .05 * math.sin(x * 3)
                B.boite((x - .035, .03, .08), (x + .035, .055, h), BOISERIE)
                pan(B, [(x - .035, .03, h), (x + .035, .03, h), (x, .03, h + .09)], BOISERIE)
        solide(lot_, (a, -.1, 0), (b, .2, 1.4))
    for x in (porte_x - .92, porte_x + .92):
        B.boite((x - .08, -.08, 0), (x + .08, .1, 1.5), PIERRE if cloture != "piquets" else BOISERIE)
        B.tourne(x, .01, [(1.5, .1), (1.56, .05), (1.66, .085), (1.75, .002)], FER, 10)
    # palissades de bois au fond et sur les côtés
    for p, q in (((-L / 2 + .05, 3.0), (-L / 2 + .05, PROF)), ((-L / 2, PROF - .05), (L / 2, PROF - .05)), ((L / 2 - .05, PROF), (L / 2 - .05, 3.0))):
        S = paroi(p, q)
        Lg = math.dist(p, q)
        for x in np.arange(.08, Lg, .17):
            S.boite((x - .078, -.018, 0), (x + .078, .018, 1.75 + .03 * math.sin(x * 7)), PLANCHER)
        for zz in (.35, 1.4):
            S.boite((0, .018, zz), (Lg, .07, zz + .09), PLANCHER)
        ajoute(B, S)
        mur_solide(lot_, p, q, 0, 1.8, .1)
    for s in (-1, 1):
        grille(B, g, (s * (L / 2 - .05), .1), (s * (L / 2 - .05), 3.0), 1.1, 0)
        solide(lot_, (s * (L / 2 - .05) - .06, 0, 0), (s * (L / 2 - .05) + .06, 3.0, 1.2))
    # massifs
    for a, b in ((-L / 2 + .35, porte_x - 1.15), (porte_x + 1.15, L / 2 - .35)):
        if b - a > .7:
            haie_boites(M, a, b, .65, .5 if cloture == "piquets" else .72)
            for x in np.arange(a + .4, b - .2, .75):
                if G > 3.4:
                    arbuste(T, g, x, 1.75 + g.uniform(-.2, .25), g.uniform(.22, .36), g.uniform(.4, .7), g.choice(FLEURS))
                touffe(T, g, x + .35, 1.3 + g.uniform(-.2, .2), .02, .2, GAZON, 26)
    for s in (-1, 1):
        for y in np.arange(G + 2, PROF - 2, 3.1):
            x = s * (L / 2 - .65)
            if g.random() < .5:
                bananier(T, g, x, y, 0, g.randint(2, 4))
            else:
                arbuste(T, g, x, y, g.uniform(.4, .6), g.uniform(.9, 1.6), g.choice(FLEURS + (None,)))
    for _ in range(int(L * 14)):
        x, y = g.uniform(-L / 2 + .2, L / 2 - .2), g.uniform(.3, PROF - .3)
        if abs(x - porte_x) > .9:
            touffe(T, g, x, y, .01, g.uniform(.05, .1), GAZON, 9)
    lieu_y = -1.0
    vie(lot_, "allees", lieu="jardin", pts=[[porte_x, lieu_y], [porte_x, y_allee - .3]])


def mobilier(M, x, y, z, n=2):
    for k in range(n):
        a = M.g.uniform(-.35, .35)
        fauteuil(M.B, x + k * .95, y, z, a)
        vie(M.lot, "assis", p=[x + k * .95, y, z + .45], cap_rad=a - math.pi / 2, lieu="galerie")


def suspendue(M, x, y, z):
    M.T.tube([(x, y, z), (x, y, z - .55)], .005, FER, 3)
    M.T.tourne(x, y, [(z - .8, .09), (z - .62, .16)], TERRE, 10)
    for k in range(10):
        palme(M.T, M.g, (x, y, z - .6), k * .65, .55, .2, FOUGERE, 9)


def porche_lampe(M, x, y, z):
    lanterne(M.B, x, y, z)
    lampe(M.lot, x, y, z, 14.)


# ------------------------------------------------------------------ les six
def shotgun():
    M = Maison("villa_shotgun", 31)
    B, g = M.B, M.g
    W, D, G, Z0, H = 6.0, 17.0, 4.6, .85, 4.0
    x0, x1, y0, y1, Z1 = -W / 2, W / 2, G, G + D, Z0 + H
    socle(M, x0, x1, y0, y1, Z0)
    monde(B, (x0, y0, Z0), (x1, y1, Z1), CLIN_JAUNE)
    cotes(M, x0, x1, y0, y1, [(Z0 + .75, 2.1)], VOLET_TURQ_(), CLIN_JAUNE, Z0, Z1)
    S = paroi((x0, y0), (x1, y0))
    huis(S, 1.3, Z0, VOLET_TURQ_(), 1.05, 2.6, VOLET_TURQ_())
    for x in (3.1, 4.75):
        baie(S, g, x, Z0 + .25, .95, 2.65, VOLET_TURQ_(), x < 4)
    ajoute(B, S)
    # galerie
    P = 2.1
    socle(M, x0, x1, y0 - P, y0, Z0 - .12)
    monde(B, (x0 - .05, y0 - P, Z0 - .14), (x1 + .05, y0, Z0), PLANCHER)
    solide(M.lot, (x0, y0 - P, 0), (x1, y0, Z0))
    for x in np.linspace(x0 + .12, x1 - .12, 4):
        poteau(B, x, y0 - P + .12, Z0, Z1 - .35)
    for i, x in enumerate(np.linspace(x0 + .12, x1 - .12, 4)):
        for s in (-1, 1):
            if 0 <= i + s <= 3:
                dentelle(B, x, y0 - P + .12, Z1 - .69, s, BOISERIE, .65)
    frise(B, x0 + .1, x1 - .1, y0 - P + .12, Z1 - .35)

    balustres(B, -W / 2 + 2.3, x1 - .2, y0 - P + .12, Z0)
    B.boite((x0 - .2, y0 - P - .1, Z1 - .35), (x1 + .2, y0, Z1), BOISERIE)
    B.boite((x0, y0 - P + .2, Z1 - .36), (x1, y0, Z1 - .355), PLAFOND)
    for x in np.arange(x0, x1 + .01, .7):
        B.boite((x - .05, y0 - P - .3, Z1 - .28), (x + .05, y0 - P - .1, Z1 - .04), BOISERIE)
    pignon(B, x0, x1, y0 - P + .2, y1, Z1, 2.1, ARDOISE_BRUNE, CLIN_JAUNE, .35)
    # ouïe du pignon
    for r in (.34, .24, .12):
        anneau(B, (0, y0 - P + .16, Z1 + .8), r, BOISERIE, .035, 20)
    perron(M, x0 + 1.3, y0 - P, Z0, 1.5)
    mobilier(M, x0 + 3.1, y0 - .7, Z0)
    porche_lampe(M, x0 + 1.3, y0 - .5, Z0 + 2.95)
    for x in (-.4, 1.9):
        suspendue(M, x, y0 - P + .35, Z1 - .35)
    cheminee(B, 0, y0 + D * .55, Z1 + .9, Z1 + 3.0)
    solide(M.lot, (x0, y0, 0), (x1, y1, Z1))
    parcelle(M, 10.0, G - P, x0 + 1.3, "piquets", y0 - P - 1.4)
    pot(M.T, g, x1 - .5, y0 - P - .4, .02, .28, .4, "fougere")
    lieu(M.lot, "La maison jaune", "Un shotgun à galerie.", x0 + 1.3, -1.0, math.pi / 2)
    M.fin()


def VOLET_TURQ_():
    return VOLET_TURQ


def double():
    M = Maison("villa_double", 47)
    B, g = M.B, M.g
    W, D, G, Z0, H = 9.4, 15.0, 5.0, 1.0, 4.1
    x0, x1, y0, y1, Z1 = -W / 2, W / 2, G, G + D, Z0 + H
    socle(M, x0, x1, y0, y1, Z0)
    monde(B, (x0, y0, Z0), (x1, y1, Z1), CLIN_MENTHE)
    cotes(M, x0, x1, y0, y1, [(Z0 + .75, 2.2)], VOLET_ROUGE, CLIN_MENTHE, Z0, Z1)
    S = paroi((x0, y0), (x1, y0))
    for x in (W / 2 - .85, W / 2 + .85):
        huis(S, x, Z0, VOLET_ROUGE, 1.0, 2.65, VOLET_ROUGE)
    for x in (1.45, W - 1.45):
        baie(S, g, x, Z0 + .25, 1.05, 2.7, VOLET_ROUGE)
    ajoute(B, S)
    P = 2.3
    socle(M, x0, x1, y0 - P, y0, Z0 - .12)
    monde(B, (x0 - .05, y0 - P, Z0 - .14), (x1 + .05, y0, Z0), PLANCHER)
    solide(M.lot, (x0, y0 - P, 0), (x1, y0, Z0))
    X = np.linspace(x0 + .14, x1 - .14, 5)
    for i, x in enumerate(X):
        B.boite((x - .11, y0 - P + .02, Z0), (x + .11, y0 - P + .24, Z0 + .9), BOISERIE)
        B.boite((x - .075, y0 - P + .055, Z0 + .9), (x + .075, y0 - P + .205, Z1 - .35), BOISERIE)
        B.boite((x - .12, y0 - P + .01, Z1 - .5), (x + .12, y0 - P + .25, Z1 - .35), BOISERIE)
        for s in (-1, 1):
            if 0 <= i + s <= 4:
                dentelle(B, x, y0 - P + .13, Z1 - .42, s, BOISERIE, .9)
    for a, b in ((X[0], X[1]), (X[3], X[4])):
        balustres(B, a + .1, b - .1, y0 - P + .13, Z0)
    B.boite((x0 - .2, y0 - P - .1, Z1 - .35), (x1 + .2, y0, Z1), BOISERIE)
    B.boite((x0, y0 - P + .25, Z1 - .36), (x1, y0, Z1 - .355), PLAFOND)
    for x in np.arange(x0 + .1, x1, .55):
        B.boite((x - .045, y0 - P - .28, Z1 - .24), (x + .045, y0 - P - .1, Z1 - .02), BOISERIE)
    toit_croupe(B, x0, x1, y0 - P, y1, Z1 + .02, 2.5, ARDOISE, .35)
    lucarne(B, 0, y0 - .6, Z1 + 1.0, ARDOISE)
    for s in (-1, 1):
        perron(M, s * .95, y0 - P, Z0, 1.6)
        mobilier(M, s * 3.1 - .45, y0 - .75, Z0)
        porche_lampe(M, s * .95, y0 - .55, Z0 + 3.05)
        suspendue(M, s * 3.3, y0 - P + .4, Z1 - .35)
        cheminee(B, s * 2.4, y0 + D * .5, Z1 + 1.0, Z1 + 3.3)
    solide(M.lot, (x0, y0, 0), (x1, y1, Z1))
    parcelle(M, 12.0, G - P, -.95, "fer", y0 - P - 1.7)
    monde(B, (.2, 0, 0), (1.7, y0 - P - 1.7, .03), PAVE)
    lieu(M.lot, "La maison double", "Deux portes pour deux familles.", 0, -1.0, math.pi / 2)
    M.fin()


def galerie():
    M = Maison("villa_galerie", 53)
    B, g = M.B, M.g
    W, D, G, Z0, H1, H2 = 12.4, 12.0, 7.0, 1.2, 4.2, 3.9
    x0, x1, y0, y1 = -W / 2, W / 2, G, G + D
    Z1, Z2 = Z0 + H1, Z0 + H1 + H2
    socle(M, x0, x1, y0, y1, Z0)
    monde(B, (x0, y0, Z0), (x1, y1, Z2), ENDUIT_BLEU)
    cotes(M, x0, x1, y0, y1, [(Z0 + .8, 2.4), (Z1 + .6, 2.3)], VOLET_NOIR)
    X = np.linspace(x0 + 1.5, x1 - 1.5, 4)
    S = paroi((x0, y0), (x1, y0))
    for i, x in enumerate(X - x0):
        if i == 0:
            huis(S, x, Z0, VOLET_NOIR, 1.3, 3.0)
        else:
            baie(S, g, x, Z0 + .15, 1.1, 3.05, VOLET_NOIR)
        baie(S, g, x, Z1 + .15, 1.1, 2.85, VOLET_NOIR)
    for k, x in enumerate(np.arange(0, W + .01, W)):
        S.boite((x - .14, -.08, Z0), (x + .14, .02, Z2), BOISERIE)
    ajoute(B, S)
    P = 2.6
    yg = y0 - P
    socle(M, x0, x1, yg, y0, Z0 - .12)
    solide(M.lot, (x0, yg, 0), (x1, y0, Z0))
    for z in (Z0, Z1):
        monde(B, (x0 - .15, yg - .1, z - .14), (x1 + .15, y0, z), PLANCHER)
        B.boite((x0 - .2, yg - .16, z - .34), (x1 + .2, yg + .06, z - .02), BOISERIE)
    B.boite((x0, yg + .1, Z1 - .36), (x1, y0, Z1 - .345), PLAFOND), B.boite((x0, yg + .1, Z2 - .26), (x1, y0, Z2 - .245), PLAFOND)
    Px = np.linspace(x0 + .15, x1 - .15, 6)
    for x in Px:
        colonne(B, x, yg + .12, Z0, Z1 - .34, .17)
    for i, x in enumerate(Px):
        B.tube([(x, yg + .1, Z1), (x, yg + .1, Z2 - .24)], .045, FER, 8)
        B.tourne(x, yg + .1, [(Z1, .1), (Z1 + .25, .08), (Z1 + .3, .045)], FER, 8)
        for s in (-1, 1):
            if 0 <= i + s <= 5:
                dentelle(B, x, yg + .1, Z2 - .27, s, FER, .9)
    for a, b in zip(Px[:-1], Px[1:]):
        garde_fer(B, a + .06, b - .06, yg + .1, Z1, FER)
        if abs((a + b) / 2 - X[0]) > 1.3:
            balustres(B, a + .2, b - .2, yg + .12, Z0)
    for s in (-1, 1):                                         # retours des garde-corps
        S = local((s * (W / 2 - .05), 0, 0), math.pi / 2)
        garde_fer(S, yg + .15, y0 - .05, 0, Z1, FER), ajoute(B, S)
    B.boite((x0 - .2, yg - .15, Z2 - .24), (x1 + .2, y0, Z2 + .1), BOISERIE)
    corniche(B, x0, x1, yg, y1, Z2 + .5)
    monde(B, (x0, yg, Z2 + .1), (x1, y1, Z2 + .38), ENDUIT_BLEU)
    toit_croupe(B, x0, x1, yg, y1, Z2 + .58, 2.3, ARDOISE, .3)
    for x in (-3.0, 3.0):
        lucarne(B, x, yg + .9, Z2 + 1.05, ARDOISE)
    cheminee(B, x0 + 1.2, y0 + D * .5, Z2 + .5, Z2 + 4.0), cheminee(B, x1 - 1.2, y0 + D * .5, Z2 + .5, Z2 + 4.0)
    perron(M, X[0], yg, Z0, 2.0)
    mobilier(M, -.3, y0 - .8, Z0, 3)
    for x in (X[0], 1.3):
        porche_lampe(M, x, y0 - 1.0, Z1 - 1.0)
    for x in (Px[:-1] + Px[1:]) / 2:
        suspendue(M, x, yg + .35, Z1 - .35)
        if g.random() < .6:
            suspendue(M, x, yg + .35, Z2 - .26)
    solide(M.lot, (x0, y0, 0), (x1, y1, Z2))
    parcelle(M, 16.0, G - P, X[0], "fer", yg - 1.9)
    # bassin rond à vasques
    fx, fy = 2.4, 2.7
    B.tourne(fx, fy, [(0, 1.25), (.34, 1.3), (.42, 1.38), (.44, 1.2), (.30, 1.12)], PIERRE, 32)
    B.tourne(fx, fy, [(.30, 1.12), (.31, .02)], MOSAIQUE, 32)
    B.tourne(fx, fy, [(.3, .18), (.45, .07), (.85, .09), (.9, .5), (.98, .55), (.97, .05), (1.35, .05), (1.4, .26), (1.46, .3), (1.45, .04), (1.7, .03), (1.76, .07), (1.84, .004)], MARBRE, 24)
    for k in range(8):
        a = k * .785
        B.tube([(fx + math.cos(a) * (.27 + .3 * t), fy + math.sin(a) * (.27 + .3 * t), 1.45 - 1.05 * t * t) for t in np.linspace(0, 1, 7)], .006, PORCELAINE, 3)
    solide(M.lot, (fx - 1.3, fy - 1.3, 0), (fx + 1.3, fy + 1.3, .45))
    for k in range(34):
        a = k * math.tau / 34
        arbuste(M.T, g, fx + 1.75 * math.cos(a), fy + 1.75 * math.sin(a), .2, .34)
    palmier(M.T, g, 6.6, 3.6, 5.6)
    lieu(M.lot, "La maison à la double galerie", "La fontaine couvre le bruit du tramway.", X[0], -1.0, math.pi / 2)
    M.fin()


def creole():
    M = Maison("villa_creole", 61)
    B, g = M.B, M.g
    W, D, G, Z0, H1, H2 = 11.0, 10.0, 3.2, .5, 3.9, 3.5
    x0, x1, y0, y1 = -W / 2 - 1.0, W / 2 - 1.0, G, G + D
    Z1, Z2 = Z0 + H1, Z0 + H1 + H2
    monde(B, (x0, y0, 0), (x1, y1, Z2), ENDUIT_OCRE)
    cotes(M, x0, x1, y0, y1, [(Z0 + .6, 2.2), (Z1 + .5, 2.1)], VOLET_BLEU)
    X = np.linspace(1.5, W - 1.5, 4)
    S = paroi((x0, y0), (x1, y0))
    chaines(S, W, Z0, Z2, PIERRE)
    for i, x in enumerate(X):
        A = np.linspace(math.pi, 0, 13)
        S.tube([(x + .78 * math.cos(a), -.08, Z0 + 2.75 + .55 * math.sin(a)) for a in A], .11, VIEILLE_BRIQUE, 6)
        S.faces([(x + .62 * math.cos(a), -.03, Z0 + 2.82 + .42 * math.sin(a)) for a in A], [tuple(range(13))], [[(math.cos(a), math.sin(a)) for a in A]], VITRE)
        for k in range(1, 5):
            a = k * math.pi / 5
            S.poutre((x, -.05, Z0 + 2.82), (x + .62 * math.cos(a), -.05, Z0 + 2.82 + .42 * math.sin(a)), .03, .025, BOISERIE)
        if i == 1:
            huis(S, x, Z0, VOLET_BLEU, 1.1, 2.75, VOLET_BLEU)
        else:
            volets(S, x, Z0 + .1, 1.2, 2.65, -.05, VOLET_BLEU, i == 3)
            if i != 3:
                vitre(S, x - .6, x + .6, -.02, Z0 + .1, Z0 + 2.75)
                S.boite((x - .02, -.05, Z0 + .1), (x + .02, -.02, Z0 + 2.75), BOISERIE)
                for zz in (.9, 1.8):
                    S.boite((x - .6, -.05, Z0 + zz), (x + .6, -.02, Z0 + zz + .04), BOISERIE)
        baie(S, g, x, Z1 + .12, 1.05, 2.7, VOLET_BLEU)
    for _ in range(9):
        x = g.uniform(.4, W - .4)
        if min(abs(x - v) for v in X) > 1.0:
            tache(S, g, x, -.008, g.choice((g.uniform(.1, .7), g.uniform(Z2 - .7, Z2 - .2))), g.uniform(.15, .4), g.uniform(.1, .3), VIEILLE_BRIQUE)
    ajoute(B, S)
    B.boite((x0 - .03, y0 - .06, 0), (x1 + .03, y0, Z0), PIERRE)
    monde(B, (X[1] + x0 - .8, y0 - .7, 0), (X[1] + x0 + .8, y0 - .35, .18), PIERRE), monde(B, (X[1] + x0 - .8, y0 - .35, 0), (X[1] + x0 + .8, y0, .34), PIERRE)
    rampe(X[1] + x0 - .8, X[1] + x0 + .8, y0 - 1.0, y0, .02, Z0, lot(M.lot)["boites"])
    # balcon de fer sur consoles
    monde(B, (x0 + .1, y0 - 1.05, Z1 - .1), (x1 - .1, y0, Z1 + .02), PIERRE)
    for x in np.linspace(x0 + .3, x1 - .3, 6):
        B.tube([(x, y0, Z1 - .85), (x, y0 - .35, Z1 - .55), (x, y0 - .95, Z1 - .14)], .022, FER, 6)
        anneau(B, (x, y0 - .25, Z1 - .35), .14, FER)
    S = local((0, y0 - 1.0, 0))
    for a, b in zip(np.linspace(x0 + .12, x1 - .12, 6)[:-1], np.linspace(x0 + .12, x1 - .12, 6)[1:]):
        garde_fer(S, a, b, 0, Z1 + .02, FER, 1.0)
    ajoute(B, S)
    for s, x in ((-1, x0 + .14), (1, x1 - .14)):
        S = local((x, 0, 0), math.pi / 2)
        garde_fer(S, y0 - .98, y0, 0, Z1 + .02, FER), ajoute(B, S)
    for x in (x0 + .6, x0 + 3.9, x1 - 2.1, x1 - .6):
        pot(M.T, g, x, y0 - .7, Z1 + .02, .17, .28, g.choice(("fougere", "fleurs", "buis")))
    # toit à deux pans, faîtage le long de la rue, deux lucarnes
    ym, F, deb = (y0 + y1) / 2, 2.8, .4
    zb = Z2 - .15
    pan(B, [(x0 - .15, y0 - deb, zb), (x1 + .15, y0 - deb, zb), (x1 + .15, ym, Z2 + F), (x0 - .15, ym, Z2 + F)], ARDOISE_BRUNE)
    pan(B, [(x1 + .15, y1 + deb, zb), (x0 - .15, y1 + deb, zb), (x0 - .15, ym, Z2 + F), (x1 + .15, ym, Z2 + F)], ARDOISE_BRUNE)
    for x, o in ((x0, -1), (x1, 1)):
        pan(B, [(x, y0, Z2), (x, y1, Z2), (x, ym, Z2 + F - .1)][::o], ENDUIT_OCRE)
        cheminee(B, x - o * .45, ym, Z2 + F - .8, Z2 + F + 1.1)
    B.tube([(x0 - .15, ym, Z2 + F), (x1 + .15, ym, Z2 + F)], .07, FER, 6)
    B.boite((x0 - .1, y0 - .3, Z2 - .35), (x1 + .1, y0, Z2 - .1), BOISERIE)
    for x in (-3.6, .4):
        lucarne(B, x, y0 + .75, Z2 + .75, ARDOISE_BRUNE)
    # porte cochère sur le côté : arche de brique et vantaux entrouverts vers la cour
    a, b = x1, 7.0
    for p, q in ((a, a + .35), (b - .35, b)):
        monde(B, (p, y0, 0), (q, y0 + .45, 2.9), ENDUIT_OCRE)
    cx, r = (a + b) / 2, (b - a) / 2 - .35
    B.tube([(cx + (r + .08) * math.cos(t), y0 + .1, 2.6 + .7 * math.sin(t)) for t in np.linspace(math.pi, 0, 15)], .14, VIEILLE_BRIQUE, 6)
    for p, c, sg in ((a + .35, math.radians(70), 1), (b - .35, math.radians(110), 1)):
        battant(B, p, y0 + .25, .03, r - .02, 2.45, c, VOLET_BLEU)
    solide(M.lot, (x0, y0, 0), (x1, y1, Z2))
    porche_lampe(M, X[1] + x0 + .95, y0 - .25, Z0 + 2.5)
    lanterne_mur(B, b - .2, y0, 2.0)
    parcelle(M, 14.0, G, X[1] + x0, "briques", y0 - 1.0)
    mobilier(M, x0 + 3.2, y1 + 1.2, .02)
    table_ronde(B, cx, y1 - 2.0, .02, .34, PIERRE, g)
    for s in (-1, 1):
        chaise(B, cx + s * .65, y1 - 2.0, .02, -s * math.pi / 2)
    pot(M.T, g, cx - .5, y0 + 2.5, .02, .3, .45, "fougere"), bananier(M.T, g, cx, y1 + 3, 0, 5)
    lierre(M.T, g, (6.9, PROF - .2), (-6.9, PROF - .2), 2.1, 0, 2600, FL_BOUG)
    lieu(M.lot, "La maison créole", "La porte cochère laisse voir la cour.", X[1] + x0, -1.0, math.pi / 2)
    M.fin()


def chapiteau(B, x, y, z, r):
    B.tourne(x, y, [(z, r * .9), (z + .1, r * 1.05), (z + .42, r * 1.45)], BOISERIE, 16)
    for k in range(10):
        a = k * math.tau / 10
        for zz, l, rr in ((.02, .26, 1.0), (.17, .24, 1.15)):
            c, s = math.cos(a + zz * 3), math.sin(a + zz * 3)
            B.tube([(x + c * r * rr, y + s * r * rr, z + zz), (x + c * r * (rr + .2), y + s * r * (rr + .2), z + zz + l), (x + c * r * (rr + .42), y + s * r * (rr + .42), z + zz + l - .05)], [.035, .025, .006], BOISERIE, 4)
    B.boite((x - r * 1.55, y - r * 1.55, z + .42), (x + r * 1.55, y + r * 1.55, z + .54), BOISERIE)


def neoclassique():
    M = Maison("villa_neoclassique", 71)
    B, g = M.B, M.g
    W, D, G, Z0, H1, H2 = 13.6, 11.5, 8.4, 1.25, 4.2, 3.9
    x0, x1, y0, y1 = -W / 2, W / 2, G, G + D
    Z1, Z2 = Z0 + H1, Z0 + H1 + H2
    socle(M, x0, x1, y0, y1, Z0)
    monde(B, (x0, y0, Z0), (x1, y1, Z2), ENDUIT_BLANC)
    cotes(M, x0, x1, y0, y1, [(Z0 + .8, 2.4), (Z1 + .6, 2.3)], VOLET_VERT)
    S = paroi((x0, y0), (x1, y0))
    for i, x in enumerate(np.linspace(1.5, W - 1.5, 5)):
        if i == 2:
            huis(S, x, Z0, VOLET_VERT, 1.5, 3.05)
            huis(S, x, Z1, VOLET_VERT, 1.2, 2.6)
        else:
            baie(S, g, x, Z0 + .2, 1.1, 3.0, VOLET_VERT)
            baie(S, g, x, Z1 + .2, 1.1, 2.8, VOLET_VERT)
    ajoute(B, S)
    P = 2.8
    yg = y0 - P
    monde(B, (x0 - .2, yg - .3, 0), (x1 + .2, y0, Z0 - .12), BRIQUE)
    monde(B, (x0 - .25, yg - .35, Z0 - .14), (x1 + .25, y0, Z0), PIERRE)
    solide(M.lot, (x0 - .2, yg - .35, 0), (x1 + .2, y0, Z0))
    X = np.linspace(x0 + .35, x1 - .35, 6)
    for x in X:
        colonne(B, x, yg + .2, Z0, Z2 - .55, .27)
        chapiteau(B, x, yg + .2, Z2 - .84, .23)
        solide(M.lot, (x - .28, yg - .08, Z0), (x + .28, yg + .48, Z2))
        for k in range(16):
            a = k * math.tau / 16
            B.tube([(x + math.cos(a) * .262, yg + .2 + math.sin(a) * .262, Z0 + .4), (x + math.cos(a) * .228, yg + .2 + math.sin(a) * .228, Z2 - .95)], .014, BOISERIE, 3)
    monde(B, (-2.4, y0 - 1.0, Z1 - .2), (2.4, y0, Z1 - .02), PIERRE)
    for x in (-2.2, -.9, .9, 2.2):
        B.tube([(x, y0, Z1 - .8), (x, y0 - .85, Z1 - .22)], .03, FER, 6), anneau(B, (x, y0 - .3, Z1 - .42), .12, FER)
    S = local((0, y0 - .95, 0))
    garde_fer(S, -2.35, 2.35, 0, Z1 - .02, FER), ajoute(B, S)
    # entablement et fronton
    for z, d, h in ((Z2 - .3, .1, .5), (Z2 + .2, .0, .45), (Z2 + .65, .38, .18)):
        B.boite((x0 - .15 - d, yg - .12 - d, z), (x1 + .15 + d, y1 + .1 + d, z + h), BOISERIE)
    for x in np.arange(x0, x1 + .01, .3):
        B.boite((x - .07, yg - .4, Z2 + .51), (x + .07, yg - .12, Z2 + .65), BOISERIE)
    zf, hf = Z2 + .83, 2.5
    pan(B, [(x0, yg - .1, zf), (x1, yg - .1, zf), (0, yg - .1, zf + hf)], ENDUIT_BLANC)
    for s in (-1, 1):
        B.poutre((s * (W / 2 + .5), yg - .25, zf), (0, yg - .25, zf + hf + .1), .4, .2, BOISERIE)
        P_ = [(s * (W / 2 + .5), yg - .45, zf + .08), (0, yg - .45, zf + hf + .2), (0, y1 + .5, zf + hf + .2), (s * (W / 2 + .5), y1 + .5, zf + .08)]
        pan(B, P_[::-s], ARDOISE)
    pan(B, [(x1, y1, zf), (x0, y1, zf), (0, y1, zf + hf)], ENDUIT_BLANC)
    A = np.linspace(math.pi, 0, 17)
    B.faces([(1.1 * math.cos(a), yg - .12, zf + .35 + .9 * math.sin(a)) for a in A], [tuple(range(17))], [[(math.cos(a), math.sin(a)) for a in A]], VITRE)
    B.tube([(1.15 * math.cos(a), yg - .15, zf + .35 + .95 * math.sin(a)) for a in A], .08, BOISERIE, 8)
    B.boite((-1.25, yg - .2, zf + .25), (1.25, yg - .1, zf + .37), BOISERIE)
    for k in range(1, 8):
        a = k * math.pi / 8
        B.poutre((0, yg - .14, zf + .35), (1.1 * math.cos(a), yg - .14, zf + .35 + .9 * math.sin(a)), .03, .025, BOISERIE)
    cheminee(B, x0 + 1.5, y0 + D * .6, Z2 + .8, Z2 + 4.2), cheminee(B, x1 - 1.5, y0 + D * .6, Z2 + .8, Z2 + 4.2)
    perron(M, 0, yg - .35, Z0, 3.0, PIERRE)
    mobilier(M, -5.3, y0 - .9, Z0), mobilier(M, 3.6, y0 - .9, Z0)
    for x in (-1.4, 1.4):
        porche_lampe(M, x, y0 - 1.3, Z0 + 3.0)
    for x in (-4.9, -2.4, 2.4, 4.9):
        pot(M.T, g, x, yg + .7, Z0, .25, .45, "buis", CHAUX)
    solide(M.lot, (x0, y0, 0), (x1, y1, Z2))
    parcelle(M, 18.0, G - P, 0, "fer", yg - 2.4)
    for s in (-1, 1):                                         # parterres de buis
        a, b = sorted((s * 1.4, s * 5.4))
        for y in (2.0, 4.2):
            haie(M.T, g, a, b, y, .42, .34)
        for x in (a, b):
            for y in np.arange(2.3, 4.1, .35):
                feuillage(M.T, g, (x + .1 * s, y, .2), (.18, .2, .2), 90, [BUIS], (.03, .05))
        monde(B, (a + .2, 2.2, 0), (b - .2, 4.0, .035), GRAVIER)
        pot(M.T, g, (a + b) / 2, 3.1, .03, .35, .5, "buis", CHAUX)
    magnolia(M, -7.4, 4.3, 5.4), magnolia(M, 7.4, 4.0, 4.8)
    lieu(M.lot, "La maison aux colonnes", "Six colonnes et un fronton.", 0, -1.0, math.pi / 2)
    M.fin()


def gothique():
    M = Maison("villa_gothique", 83)
    B, g = M.B, M.g
    W, D, G, Z0, H1, H2 = 12.0, 11.0, 7.0, 1.1, 3.9, 3.6
    x0, x1, y0, y1 = -W / 2, W / 2, G, G + D
    Z1, Z2 = Z0 + H1, Z0 + H1 + H2
    socle(M, x0, x1, y0, y1, Z0)
    monde(B, (x0, y0, Z0), (x1, y1, Z2), CLIN_GRIS)
    cotes(M, x0, x1, y0, y1, [(Z0 + .8, 2.3), (Z1 + .5, 2.2)], VOLET_NOIR, CLIN_GRIS, Z0, Z2)
    S = paroi((x0, y0), (x1, y0))
    huis(S, 6.0, Z0, VOLET_NOIR, 1.3, 2.75)
    for x in (2.0, 4.1, 7.9, 10.0):
        if x < 7:
            baie(S, g, x, Z0 + .2, 1.0, 2.7, VOLET_NOIR)
        baie(S, g, x, Z1 + .35, .95, 2.3, VOLET_NOIR, arc=True)
    ajoute(B, S)
    # avant-corps à pans à droite, sur deux niveaux
    Q = [(1.2, y0), (2.0, y0 - 1.5), (4.8, y0 - 1.5), (5.6, y0)]
    monde(B, (2.0, y0 - 1.45, 0), (4.8, y0, Z2), CLIN_GRIS)
    for p, q in zip(Q[:-1], Q[1:]):
        S = paroi(p, q)
        L = math.dist(p, q)
        monde(S, (0, -.0, 0), (L, .06, Z2), CLIN_GRIS)
        bardage(S, L, Z0, Z2, CLIN_GRIS)
        for z in (Z0 + .5, Z1 + .4):
            for x in ([L / 2] if L < 2 else [L / 2 - .62, L / 2 + .62]):
                vitre(S, x - .42, x + .42, -.07, z, z + 2.3)
                for u in (x - .46, x + .46):
                    S.boite((u - .05, -.12, z), (u + .05, -.02, z + 2.3), BOISERIE)
                for zz in (z - .08, z + 1.15, z + 2.3):
                    S.boite((x - .55, -.14, zz), (x + .55, -.02, zz + .1), BOISERIE)
                S.boite((x - .02, -.1, z), (x + .02, -.05, z + 2.3), BOISERIE)
        for z in (Z0 - .1, Z1 - .15, Z2 - .25):
            S.boite((-.08, -.16, z), (L + .08, .02, z + .22), BOISERIE)
        ajoute(B, S)
    solide(M.lot, (1.4, y0 - 1.5, 0), (5.4, y0, Z2))
    # toits : croupe principale, deux pignons aigus sur rue
    toit_croupe(B, x0, x1, y0 + .6, y1, Z2, 3.4, ARDOISE_BRUNE, .4)
    pignon(B, x0 + .5, x0 + 5.3, y0 - .1, y0 + 5.0, Z2, 3.3, ARDOISE_BRUNE, CLIN_GRIS, .5)
    pignon(B, 1.1, 5.7, y0 - 1.55, y0 + 4.5, Z2, 3.3, ARDOISE_BRUNE, CLIN_GRIS, .5)
    for cx, yy in ((x0 + 2.9, y0 - .1), (3.4, y0 - 1.55)):
        A = [(-.45, .25), (.45, .25), (.45, 1.1), (0, 1.75), (-.45, 1.1)]
        B.faces([(cx + a, yy - .03, Z2 + b) for a, b in A], [(0, 1, 2, 3, 4)], [A], LUMIERE if cx < 0 else VITRE)
        B.tube([(cx + a, yy - .06, Z2 + b) for a, b in A + A[:1]], .06, BOISERIE, 6)
        B.poutre((cx, yy - .06, Z2 + .25), (cx, yy - .06, Z2 + 1.75), .04, .04, BOISERIE)
    for x in (x0 + 1.0, x1 - 1.0):
        cheminee(B, x, y0 + D * .62, Z2 + .5, Z2 + 4.6)
    # galerie à arcades de fonte, balustrade à l'étage
    P = 2.4
    yg = y0 - P
    xa, xb = x0 - .2, 1.3
    socle(M, xa, xb, yg, y0, Z0 - .12)
    solide(M.lot, (xa, yg, 0), (xb, y0, Z0))
    monde(B, (xa - .1, yg - .1, Z0 - .14), (xb, y0, Z0), PLANCHER)
    monde(B, (xa - .1, yg - .1, Z1 - .14), (xb, y0, Z1), PLANCHER)
    B.boite((xa - .2, yg - .16, Z1 - .4), (xb, yg + .06, Z1 - .02), BOISERIE)
    B.boite((xa, yg + .1, Z1 - .42), (xb, y0, Z1 - .405), PLAFOND)
    X = np.linspace(xa + .1, xb - .1, 4)
    for x in X:
        for u in (-.09, .09):
            B.tube([(x + u, yg + .1, Z0), (x + u, yg + .1, Z1 - .9)], .032, FER_VERT, 8)
        for z in np.arange(Z0 + .2, Z1 - 1.0, .25):
            anneau(B, (x, yg + .1, z), .075, FER_VERT, .008, 8)
        poteau(B, x, yg + .1, Z1, Z1 + 1.0, .06)
    for a, b in zip(X[:-1], X[1:]):
        m, r = (a + b) / 2, (b - a) / 2 - .09
        A = np.linspace(math.pi, 0, 21)
        for k, dz in enumerate((0, .14)):
            B.tube([(m + (r - k * .1) * math.cos(t), yg + .1, Z1 - .95 + (.55 - dz) * math.sin(t)) for t in A], .016, FER_VERT, 5)
        for t in np.linspace(.15, math.pi - .15, 9):
            anneau(B, (m + (r - .05) * math.cos(t), yg + .1, Z1 - .95 + .48 * math.sin(t)), .05, FER_VERT, .007, 8)
        for t in np.linspace(.12, .6, 4):
            for sg in (-1, 1):
                anneau(B, (m + sg * r * (1 - t * .45), yg + .1, Z1 - .45 - .0 - t * .1), .07 * (1 - t), FER_VERT, .007, 8)
        garde_fer(B, a + .09, b - .09, yg + .1, Z1, FER_VERT)
        if not a < .0 < b:
            garde_fer(B, a + .09, b - .09, yg + .1, Z0, FER_VERT)
        suspendue(M, m, yg + .35, Z1 - .9)
    px = 0.0
    perron(M, px, yg, Z0, 1.7)
    mobilier(M, x0 + .9, y0 - .8, Z0, 2)
    porche_lampe(M, px, y0 - .9, Z1 - 1.0)
    solide(M.lot, (x0, y0, 0), (x1, y1, Z2))
    parcelle(M, 16.0, G - P, px, "fer", yg - 1.9)
    magnolia(M, -6.3, 2.9, 4.6), palmier(M.T, g, 6.6, 3.4, 4.8), palmier(M.T, g, 7.0, 6.0, 3.6)
    lierre(M.T, g, (5.95, y0 - .25), (5.95, y0 - .1), 5.5, 0, 700)
    lieu(M.lot, "La maison aux pignons", "Bois gris et dentelles blanches.", px, -1.0, math.pi / 2)
    M.fin()


def construit():
    shotgun(), double(), galerie(), creole(), neoclassique(), gothique()
