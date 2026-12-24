"""Café d'angle « Chez Odalie » (enseigne inventée) : pan coupé, terrasse, auvent, galerie de fonte, salle complète où l'on entre.
Lot de 18 x 20 m, avenue en y = 0, rue transversale à gauche (x = -9)."""
from gd_lieux_base import *  # noqa: F403

LOT = "cafe"
A, Bp, C, D, E = (-4.6, 3.4), (6.8, 3.4), (6.8, 15.0), (-7.0, 15.0), (-7.0, 5.8)
EP, Z0, H, H2 = .3, .14, 4.25, 7.7
BOIS_V = VOLET_VERT


def assis(x, y, tx, ty, z=Z0):
    vie(LOT, "assis", p=[x, y, z + .47], cap_rad=math.atan2(ty - y, tx - x), lieu="cafe")


def siege(B, x, y, tx, ty, z):
    chaise(B, x, y, z, math.atan2(ty - y, tx - x) + math.pi / 2)


def beignet(B, g, x, y, z):
    r = g.uniform(.038, .048)
    S = local((x, y, z), g.uniform(0, 3.14))
    S.boite((-r, -r * .8, 0), (r, r * .8, r * .75), PAIN)
    S.boite((-r * .8, -r * .6, r * .75), (r * .8, r * .6, r * .95), SUCRE)
    ajoute(B, S)


def gateau(B, g, x, y, z):
    B.tourne(x, y, [(z, .11), (z + .012, .12), (z + .014, .02)], PORCELAINE, 16)
    B.tourne(x, y, [(z + .014, .095), (z + .09, .095), (z + .092, .005)], g.choice((PAIN, SUCRE, CAFE_BRUN)), 16)
    for k in range(7):
        a = k * .9
        B.tourne(x + .06 * math.cos(a), y + .06 * math.sin(a), [(z + .09, .012), (z + .105, .014), (z + .118, .002)], FRAISE, 6)


def ventilateur(B, x, y, z):
    B.tube([(x, y, z), (x, y, z - .35)], .018, FER, 6)
    B.tourne(x, y, [(z - .5, .03), (z - .46, .12), (z - .36, .10), (z - .32, .02)], LAITON, 14)
    for k in range(5):
        a = k * math.tau / 5 + .3
        c, s = math.cos(a), math.sin(a)
        B.poutre((x + c * .14, y + s * .14, z - .43), (x + c * .75, y + s * .75, z - .43), .17, .012, CERISIER, roulis=.2)


def suspension(B, x, y, plafond, z):
    B.tube([(x, y, plafond), (x, y, z + .16)], .006, NOIR, 4)
    B.tourne(x, y, [(z, .19), (z + .02, .18), (z + .13, .08), (z + .17, .02)], VERT_ROUILLE, 16)
    B.tourne(x, y, [(z - .06, .02), (z - .02, .055), (z + .03, .02)], AMPOULE, 8)


def ardoise_menu(B, x, y, z, w, h, titre, lignes, cap=0.):
    S = local((x, y, z), cap)
    S.boite((-w / 2 - .06, -.02, -.06), (w / 2 + .06, .02, h + .06), CERISIER)
    S.boite((-w / 2, -.028, 0), (w / 2, .0, h), ARDOISINE)
    texte(S, titre, (0, -.033, h - .12), .13, CRAIE, ep=.004)
    for k, l in enumerate(lignes):
        texte(S, l, (0, -.033, h - .32 - k * .14), .083, CRAIE, ep=.004)
    ajoute(B, S)


def auvent(B, x0, x1, y0, y1, z0, z1, m1, m2):
    """Toile rayée de (y1, z1), au mur, à (y0, z0), au-dessus du trottoir ; lambrequin festonné."""
    n = int((x1 - x0) / .32)
    w = (x1 - x0) / n
    for k in range(n):
        m = m1 if k % 2 else m2
        a, b = x0 + k * w, x0 + (k + 1) * w
        ym, zm = (y0 + y1) / 2, (z0 + z1) / 2 + .07
        for (ya, za), (yb, zb) in (((y1, z1), (ym, zm)), ((ym, zm), (y0, z0))):
            B.quad([(a, ya, za), (a, yb, zb), (b, yb, zb), (b, ya, za)], m)
            B.quad([(a, ya, za - .012), (b, ya, za - .012), (b, yb, zb - .012), (a, yb, zb - .012)], m)
        P = [(a, y0, z0), (a, y0, z0 - .18)] + [(a + w * t, y0, z0 - .18 - .07 * math.sin(math.pi * t)) for t in (.25, .5, .75)] + [(b, y0, z0 - .18), (b, y0, z0)]
        B.faces(P, [tuple(range(len(P)))], [[(p[0], p[2]) for p in P]], m)
    B.tube([(x0, y0, z0), (x1, y0, z0)], .018, FER, 6)
    for x in (x0 + .05, x1 - .05):
        B.tube([(x, y1, z1 - 1.0), (x, y0, z0 - .02)], .015, FER, 6)


def facade(B, V, p, q, baies, portes, nom_haut):
    """Un mur du café : rez-de-chaussée percé, devanture de bois, étage à persiennes, corniche."""
    g = random.Random(int(abs(p[0] * 31 + p[1] * 7)) + 5)
    L = math.dist(p, q)
    S, SV = paroi(p, q), paroi(p, q)
    e = EP / 2
    hautes = [(s, 1.15) for s in nom_haut]
    troues = [(s - w / 2, s + w / 2, .72, 3.45) for s, w in baies] + [(s - w / 2, s + w / 2, 0, 3.25) for s, w in portes]
    mur(B, p, q, 0, H, EP, ENDUIT_OCRE, troues, mi=MUR_CAFE)
    mur(B, p, q, H, H2, EP, ENDUIT_OCRE, [(s - w / 2, s + w / 2, 4.55, 7.0) for s, w in hautes], mi=MUR_CAFE)
    mur_solide(LOT, p, q, 0, H2, EP, troues)
    for s, w in baies:
        vitrage(S, SV, s, .72, w, 2.73, EP, BOIS_V, 3, 3)
        S.boite((s - w / 2 - .14, -e - .045, .06), (s + w / 2 + .14, -e, .66), BOIS_V)          # allège à panneaux
        for k in range(3):
            a = s - w / 2 + k * w / 3 + .06
            S.boite((a, -e - .07, .16), (a + w / 3 - .12, -e - .04, .54), BOIS_V)
    for s, w in portes:
        for x in (s - w / 2 - .09, s + w / 2 + .09):
            S.boite((x - .09, -e - .07, 0), (x + .09, e + .03, 3.25), BOIS_V)
        S.boite((s - w / 2, -.04, 2.7), (s + w / 2, .04, 2.8), BOIS_V)
        vitrage(S, SV, s, 2.8, w, .45, EP, BOIS_V, 4, 1, casing=False)
        S.boite((s - w / 2 - .1, -e - .12, 0), (s + w / 2 + .1, e, Z0), PIERRE)
        battant(S, s - w / 2, .06, Z0, w / 2, 2.55, math.radians(96), BOIS_V, VERRE)
        battant(S, s + w / 2, .06, Z0, w / 2, 2.55, math.radians(84), BOIS_V, VERRE)
    for x in (0.08, L - .08):
        S.boite((x - .12, -e - .07, 0), (x + .12, -e, 3.55), BOIS_V)
    S.boite((-.1, -e - .09, 3.55), (L + .1, -e, 4.1), BOIS_V)                                   # bandeau d'enseigne
    for z in (3.56, 4.03):
        S.boite((-.1, -e - .12, z), (L + .1, -e - .09, z + .04), OR)
    for s, w in hautes:
        vitrage(S, SV, s, 4.55, w, 2.45, EP, BOISERIE, 2, 4)
        volets(S, s, 4.55, w, 2.45, -e, BOIS_V, g.random() < .25)
        S.boite((s - w / 2, e - .02, 4.55), (s + w / 2, e, 7.0), TOILE_CREME if g.random() < .5 else NOIR)           # rideau derrière la vitre
    for z, d, h in ((H2 - .05, .22, .14), (H2 + .09, .34, .12), (H2 + .55, .18, .09)):
        S.boite((-d, -e - d, z), (L + d, e, z + h), BOISERIE)
    monde(S, (0, -e, H2 + .21), (L, e, H2 + .55), ENDUIT_OCRE)
    for x in np.arange(.15, L, .32):
        S.boite((x - .05, -e - .26, H2 - .2), (x + .05, -e, H2 - .05), BOISERIE)
    for _ in range(int(L * .7)):                                                                 # enduit tombé au pied et sous la corniche
        x = g.uniform(.3, L - .3)
        if all(abs(x - s) > w / 2 + .3 for s, w in baies + portes):
            tache(S, g, x, -e - .006, g.uniform(.1, .5), g.uniform(.08, .2), g.uniform(.05, .16), VIEILLE_BRIQUE)
        else:
            tache(S, g, x, -e - .006, g.uniform(7.3, 7.55), g.uniform(.08, .25), g.uniform(.04, .1), VIEILLE_BRIQUE)
    ajoute(B, S), ajoute(V, SV)


def salle(B, V, g):
    # sol en damier, plinthes, lambris de merisier, plafond à caissons
    sol = [(-6.95, 5.82), (-4.62, 3.45), (6.75, 3.45), (6.75, 14.95), (-6.95, 14.95)]
    B.faces([(x, y, Z0) for x, y in sol], [(0, 1, 2, 3, 4)], [[(x, y) for x, y in sol]], DAMIER)
    B.faces([(x, y, H - .02) for x, y in sol][::-1], [(0, 1, 2, 3, 4)], [[(x, y) for x, y in sol][::-1]], ENDUIT_BLANC)
    B.faces([(x, y, H + .02) for x, y in sol], [(0, 1, 2, 3, 4)], [[(x, y) for x, y in sol]], PLANCHER)
    solide(LOT, (-6.9, 5.8, 0), (6.7, 14.9, Z0)), solide(LOT, (-4.7, 3.4, 0), (6.7, 5.8, Z0))
    solide_o(LOT, -5.55, 4.85, 0, Z0 - .004, 1.7, .5, -math.pi / 4)
    for x in np.arange(-5.0, 6.5, 1.55):
        B.boite((x, 3.6, H - .13), (x + .14, 14.85, H - .02), BOISERIE)
    for y in np.arange(5.4, 14.0, 2.1):
        B.boite((-6.85, y, H - .10), (6.65, y + .12, H - .02), BOISERIE)
    for p, q in (((6.65, 3.55), (6.65, 14.85)), ((6.65, 14.85), (-6.85, 14.85)), ((-6.85, 14.85), (-6.85, 5.8))):
        S = paroi(p, q)                                       # ici le dedans est à gauche : y > 0
        L = math.dist(p, q)
        S.boite((0, 0, 1.12), (L, .07, 1.18), CERISIER), S.boite((0, 0, Z0), (L, .05, .3), CERISIER), S.boite((0, 0, .3), (L, .022, 1.12), CERISIER)
        for x in np.arange(.15, L - .5, .72):
            S.boite((x, .022, .42), (x + .5, .038, 1.0), CERISIER)
        ajoute(B, S)
    # comptoir : façade à panneaux, plateau de marbre, repose-pieds de laiton
    X0, X1, Y0, Y1, ZC = -2.9, 4.6, 11.55, 12.25, Z0 + 1.08
    B.boite((X0, Y0, Z0), (X1, Y1, ZC - .06), CERISIER)
    B.boite((X0 - .1, Y0 - .16, ZC - .06), (X1 + .1, Y1 + .06, ZC), MARBRE)
    for x in np.arange(X0 + .1, X1 - .7, .82):
        B.boite((x, Y0 - .025, Z0 + .18), (x + .66, Y0, ZC - .2), CERISIER)
        for zz in (Z0 + .18, ZC - .23):
            B.boite((x, Y0 - .04, zz), (x + .66, Y0 - .025, zz + .03), LAITON)
    B.tube([(X0, Y0 - .17, Z0 + .2), (X1, Y0 - .17, Z0 + .2)], .025, LAITON, 8)
    for x in np.arange(X0 + .2, X1, 1.2):
        B.tube([(x, Y0 - .17, Z0 + .2), (x, Y0, Z0 + .2)], .014, LAITON, 6)
    solide(LOT, (X0 - .1, Y0 - .2, 0), (X1 + .1, Y1 + .05, ZC))
    for x in (-2.0, -.9, .2, 1.3):                             # tabourets
        B.tourne(x, 11.0, [(Z0, .19), (Z0 + .03, .17), (Z0 + .06, .03), (Z0 + .70, .028), (Z0 + .72, .06)], CHROME, 14)
        B.tourne(x, 11.0, [(Z0 + .72, .16), (Z0 + .76, .175), (Z0 + .80, .15), (Z0 + .805, .01)], VELOURS_OCRE, 18)
        B.tube([(x + .15 * math.cos(t), 11.0 + .15 * math.sin(t), Z0 + .28) for t in np.linspace(0, math.tau, 17)], .01, CHROME, 5)
        vie(LOT, "assis", p=[x, 11.0, Z0 + .8], cap_rad=math.pi / 2, lieu="cafe")
    for x in (-1.6, .9, 3.4):
        tasse(B, x, Y0 + .1, ZC, g.uniform(0, 6))
    # caisse enregistreuse de laiton
    B.boite((-2.6, 11.72, ZC), (-2.1, 12.1, ZC + .22), LAITON), B.boite((-2.55, 11.9, ZC + .22), (-2.15, 12.08, ZC + .46), LAITON)
    for i in range(5):
        for j in range(2):
            B.tourne(-2.52 + i * .085, 11.76 + j * .06, [(ZC + .22, .012), (ZC + .25 + j * .02, .018)], PORCELAINE, 6)
    B.tube([(-2.1, 11.95, ZC + .3), (-2.03, 11.95, ZC + .38)], .012, CHROME, 6)
    # vitrine à pâtisseries : cadre chromé, verre, trois plateaux
    a, b, c, d = 1.9, 4.5, 11.62, 12.15
    for x in (a, b, (a + b) / 2):
        for y in (c, d):
            B.tube([(x, y, ZC), (x, y, ZC + .6)], .012, LAITON, 6)
    for z in (ZC + .02, ZC + .3, ZC + .6):
        for y in (c, d):
            B.tube([(a, y, z), (b, y, z)], .012, LAITON, 6)
        for x in (a, b):
            B.tube([(x, c, z), (x, d, z)], .012, LAITON, 6)
    for P in ([(a, c, ZC), (b, c, ZC), (b, c, ZC + .6), (a, c, ZC + .6)], [(a, c, ZC + .6), (b, c, ZC + .6), (b, d, ZC + .6), (a, d, ZC + .6)],
              [(a, c, ZC), (a, d, ZC), (a, d, ZC + .6), (a, c, ZC + .6)], [(b, c, ZC), (b, d, ZC), (b, d, ZC + .6), (b, c, ZC + .6)]):
        V.quad(P, VERRE)
    B.boite((a + .03, c + .03, ZC + .30), (b - .03, d - .03, ZC + .31), CHROME)
    for x in np.arange(a + .18, a + 1.2, .12):
        for y in np.arange(c + .1, d - .05, .11):
            beignet(B, g, x, y, ZC + .31)
            if (int(x * 8) + int(y * 9)) % 3 == 0:
                beignet(B, g, x + .02, y, ZC + .36)
    for x in (3.45, 3.8, 4.2):
        gateau(B, g, x, 11.88, ZC + .31), gateau(B, g, x - .1, 11.9, ZC + .01)
    for x in np.arange(a + .12, a + 1.3, .14):
        for y in (c + .12, c + .3):
            S = local((x, y, ZC + .01), g.uniform(-.5, .5))
            S.tube([(-.05, -.02, .02), (-.02, .015, .035), (.02, .015, .035), (.05, -.02, .02)], [.008, .026, .026, .008], PAIN, 8)
            ajoute(B, S)
    # cloche à gâteau sur le comptoir
    gateau(B, g, .2, 11.85, ZC + .02)
    for t in np.linspace(0, math.pi, 6, endpoint=False):
        pass
    V.tourne(.2, 11.85, [(ZC + .02, .15), (ZC + .17, .145), (ZC + .24, .09), (ZC + .26, .01)], VERRE, 18)
    B.tourne(.2, 11.85, [(ZC + .26, .012), (ZC + .29, .025), (ZC + .31, .005)], CHROME, 8)
    # arrière-comptoir : meuble bas, miroir, étagères de bocaux, tasses et bouteilles
    B.boite((-2.9, 14.25, Z0), (5.2, 14.85, Z0 + .92), CERISIER), B.boite((-2.95, 14.2, Z0 + .92), (5.25, 14.85, Z0 + .97), MARBRE_GRIS)
    solide(LOT, (-2.9, 14.2, 0), (5.2, 14.9, Z0 + 1.0))
    for x in np.arange(-2.8, 5.0, .7):
        B.boite((x, 14.23, Z0 + .1), (x + .6, 14.25, Z0 + .84), CERISIER), B.tourne(x + .52, 14.21, [(Z0 + .5, .01), (Z0 + .52, .022), (Z0 + .54, .01)], LAITON, 8)
    B.boite((-1.0, 14.8, Z0 + 1.2), (3.2, 14.84, Z0 + 2.75), MIROIR)
    for x in (-1.06, 3.2):
        B.boite((x, 14.76, Z0 + 1.14), (x + .06, 14.85, Z0 + 2.81), OR)
    B.boite((-1.06, 14.76, Z0 + 2.75), (3.26, 14.85, Z0 + 2.83), OR), B.boite((-1.06, 14.76, Z0 + 1.14), (3.26, 14.85, Z0 + 1.2), OR)
    for x0, x1 in ((-2.9, -1.15), (3.35, 5.2)):
        for z in (Z0 + 1.45, Z0 + 1.95, Z0 + 2.45):
            B.boite((x0, 14.55, z), (x1, 14.85, z + .035), CERISIER)
            x = x0 + .12
            while x < x1 - .1:
                if z < Z0 + 1.6:
                    bocal(B, x, 14.68, z + .035, g.choice((CAFE_BRUN, SUCRE, PAIN, FRAISE))), bocal(B, x + .02, 14.68, z + .035, CAFE_BRUN, .05, .1) if False else None
                elif z < Z0 + 2.1:
                    for k in range(3):
                        B.tourne(x, 14.68, [(z + .035 + k * .055, .035), (z + .085 + k * .055, .045)], PORCELAINE, 10)
                else:
                    bouteille(B, x, 14.68, z + .035, g.choice((TOILE1, CAFE_BRUN, TOILE_ROUGE, CUIVRE)), g.uniform(.26, .34))
                x += .17
    # percolateur : corps de cuivre, dôme, aigle, groupes et leviers chromés
    px, py, z = .2, 14.5, Z0 + .97
    B.boite((px - .55, py - .28, z), (px + .55, py + .2, z + .08), CHROME)
    B.tourne(px, py, [(z + .08, .26), (z + .14, .24), (z + .55, .24), (z + .6, .28), (z + .63, .26)], CUIVRE, 24)
    B.tourne(px, py, [(z + .63, .25), (z + .74, .22), (z + .84, .13), (z + .88, .05)], CHROME, 24)
    B.tourne(px, py, [(z + .88, .03), (z + .93, .06), (z + .97, .02), (z + 1.02, .045), (z + 1.04, .004)], LAITON, 10)
    for zz in (z + .16, z + .52):
        B.tube([(px + .245 * math.cos(t), py + .245 * math.sin(t), zz) for t in np.linspace(0, math.tau, 25)], .012, LAITON, 6)
    for s in (-1, 1):
        B.tube([(px + s * .2, py - .14, z + .42), (px + s * .34, py - .3, z + .42), (px + s * .34, py - .3, z + .32)], .03, CHROME, 8)
        B.tube([(px + s * .34, py - .3, z + .42), (px + s * .38, py - .42, z + .56)], .012, NOIR, 6)
        tasse(B, px + s * .34, py - .3, z + .08)
        B.tube([(px + s * .24, py, z + .3), (px + s * .42, py - .1, z + .28), (px + s * .44, py - .18, z + .14)], .012, CHROME, 6)
    B.tourne(px, py - .245, [(z + .36, .01), (z + .4, .05), (z + .44, .01)], PORCELAINE, 12)
    for i in range(6):
        for j in range(2):
            tasse(B, 1.2 + i * .14, 14.4 + j * .14, z)
    mx = 2.6                                                   # moulin à café
    B.boite((mx - .14, 14.4, z), (mx + .14, 14.66, z + .28), CERISIER)
    B.tourne(mx, 14.53, [(z + .28, .06), (z + .5, .13), (z + .52, .13), (z + .53, .02)], CHROME, 14)
    B.tube([(mx + .14, 14.53, z + .2), (mx + .26, 14.53, z + .2), (mx + .26, 14.45, z + .2)], .012, LAITON, 6)
    # ardoises de la carte
    ardoise_menu(B, -4.4, 14.82, Z0 + 1.35, 2.0, 1.55, "LES CAFÉS", ["Café noir ......... 2", "Au lait à la chicorée . 3", "Café brûlot ........ 6", "Chocolat épais ..... 4", "Citronnade ........ 3"], 0.)
    ardoise_menu(B, 5.95, 14.82, Z0 + 1.35, 1.2, 1.55, "DOUCEURS", ["Beignets (3) . 4", "Calas .......... 4", "Pain perdu . 6", "Tarte pacane . 5", "Gâteau sirop . 4"], 0.)
    texte(B, "Chez Odalie", (1.1, 14.79, Z0 + 3.05), .42, OR)
    # porte de l'office, fermée
    S = local((0, 0, 0))
    battant(S, -5.9, 14.8, Z0, .95, 2.4, 0., CERISIER), ajoute(B, S)
    # banquette de velours le long du mur de droite, ses tables et ses chaises
    B.boite((6.15, 4.0, Z0), (6.62, 11.0, Z0 + .42), CERISIER)
    for y in np.arange(4.0, 10.99, .7):
        B.boite((6.1, y + .015, Z0 + .42), (6.6, y + .685, Z0 + .55), VELOURS)
        B.boite((6.45, y + .015, Z0 + .62), (6.62, y + .685, Z0 + 1.45), VELOURS)
        for zz in (Z0 + .85, Z0 + 1.2):
            B.tourne(6.445, y + .35, [(zz, .004), (zz + .012, .022), (zz + .024, .004)], LAITON, 8)
    B.boite((6.42, 4.0, Z0 + 1.45), (6.65, 11.0, Z0 + 1.52), LAITON)
    solide(LOT, (6.1, 4.0, 0), (6.7, 11.0, Z0 + .55))
    for y in (4.7, 6.45, 8.2, 9.95):
        table_ronde(B, 5.5, y, Z0, g=g)
        siege(B, 4.82, y + g.uniform(-.1, .1), 5.5, y, Z0)
        assis(4.82, y, 5.5, y)
        assis(6.33, y, 5.5, y, Z0 + .08)
        solide(LOT, (5.2, y - .3, 0), (5.8, y + .3, Z0 + .74))
    # tables de la salle
    for x, y in ((-3.6, 6.3), (-1.0, 5.3), (1.7, 5.4), (-.9, 7.9), (1.9, 8.2), (-4.3, 9.2), (-4.0, 12.1)):
        table_ronde(B, x, y, Z0, g=g)
        solide(LOT, (x - .3, y - .3, 0), (x + .3, y + .3, Z0 + .74))
        a0 = g.uniform(0, 6.28)
        for k in range(g.randint(2, 3)):
            a = a0 + k * 2.3
            cx, cy = x + .66 * math.cos(a), y + .66 * math.sin(a)
            siege(B, cx, cy, x, y, Z0)
            assis(cx, cy, x, y)
    # piano droit, tableaux, patère, plantes
    B.boite((-6.82, 6.9, Z0), (-6.3, 8.4, Z0 + 1.3), NOIR), B.boite((-6.3, 6.9, Z0 + .66), (-6.0, 8.4, Z0 + .76), NOIR)
    for k in range(30):
        y = 6.97 + k * .047
        B.boite((-6.2, y, Z0 + .76), (-6.04, y + .043, Z0 + .775), PORCELAINE)
        if k % 7 not in (2, 6):
            B.boite((-6.2, y + .032, Z0 + .775), (-6.11, y + .058, Z0 + .795), NOIR)
    lampe(LOT, -6.5, 7.6, Z0 + 1.55, 6., "int")
    B.tourne(-6.55, 7.25, [(Z0 + 1.3, .09), (Z0 + 1.33, .02), (Z0 + 1.48, .02), (Z0 + 1.5, .16), (Z0 + 1.68, .09)], TOILE_CREME, 14)
    solide(LOT, (-6.9, 6.9, 0), (-6.0, 8.4, Z0 + 1.3))
    for x, y, cap, w, h in ((-6.82, 10.4, math.pi / 2, .9, .7), (-6.82, 11.7, math.pi / 2, .6, .8), (6.6, 12.8, -math.pi / 2, 1.0, .75), (6.6, 5.6, -math.pi / 2, .7, .55), (6.6, 9.1, -math.pi / 2, .7, .55)):
        S = local((x, y, Z0 + 1.75), cap)
        S.boite((-w / 2 - .06, -.02, -.06), (w / 2 + .06, .03, h + .06), OR)
        S.boite((-w / 2, -.028, 0), (w / 2, 0, h), TOILE1 if g.random() < .5 else TOILE2)
        for _ in range(14):
            tache(S, g, g.uniform(-w * .38, w * .38), -.03 - .001 * _ / 14, g.uniform(.08, h - .1), g.uniform(.04, .14), g.uniform(.02, .07), g.choice((TOILE1, TOILE2, TOILE_CREME, VELOURS, TAPIS_OR)))
        ajoute(B, S)
    for x, y in ((-6.4, 14.3), (6.2, 13.9), (-3.9, 4.5)):
        pot(B, g, x, y, Z0, .24, .42, "fougere")
    B.tube([(-6.6, 9.6, Z0), (-6.6, 9.6, Z0 + 1.8)], .025, CERISIER, 8)
    for k in range(4):
        a = k * 1.57
        B.tube([(-6.6, 9.6, Z0 + 1.65), (-6.6 + .18 * math.cos(a), 9.6 + .18 * math.sin(a), Z0 + 1.78)], .012, LAITON, 6)
    # lumière : ventilateurs, suspensions au-dessus du comptoir, appliques
    for x, y in ((-3.2, 8.2), (1.0, 6.6), (3.9, 9.4)):
        ventilateur(B, x, y, H - .12)
    for x in (-2.0, 0., 2.0, 3.9):
        suspension(B, x, 11.7, H - .02, Z0 + 2.45)
    for x, y in ((-3.6, 6.3), (1.8, 5.4), (-1.0, 8.0), (5.5, 7.3)):
        suspension(B, x, y, H - .02, Z0 + 2.7)
        lampe(LOT, x, y, Z0 + 2.55, 14., "int")
    lampe(LOT, -.5, 12.9, Z0 + 2.6, 18., "int"), lampe(LOT, 3.5, 12.9, Z0 + 2.6, 12., "int")
    vie(LOT, "debout", p=[-.6, 13.3, Z0], cap_rad=-math.pi / 2, lieu="cafe"), vie(LOT, "debout", p=[3.0, 13.2, Z0], cap_rad=-math.pi / 2, lieu="cafe")
    vie(LOT, "debout", p=[2.6, 10.7, Z0], cap_rad=math.pi / 2, lieu="cafe")


def terrasse(B, V, T, g):
    # sol du lot : dalles devant et sur le côté, briques derrière
    B.faces([(-9, 0, .03), (9, 0, .03), (9, 15.2, .03), (-9, 15.2, .03)], [(0, 1, 2, 3)], [[(-9, 0), (9, 0), (9, 15.2), (-9, 15.2)]], DALLE) if False else None
    for a, b in (((-9, 0), (9, 3.3)), ((-9, 3.3), (-7.1, 15.15)), ((6.95, 3.3), (9, 15.15))):
        monde(B, (a[0], a[1], -.2), (b[0], b[1], .025), DALLE)
    pan(B, [(-7.1, 3.3, .025), (-4.6, 3.3, .025), (-7.1, 5.8, .025)], DALLE)
    monde(B, (-9, 15.15, -.2), (9, 20, .022), PAVE)
    # auvent rayé sur la devanture de l'avenue
    auvent(B, -4.3, 6.7, 1.55, 3.22, 2.85, 3.5, TOILE_VERTE, TOILE_CREME)
    guirlande(T, g, (-4.3, 1.62, 2.62), (1.2, 1.62, 2.62), pend=.14), guirlande(T, g, (1.2, 1.62, 2.62), (6.7, 1.62, 2.62), pend=.14)
    lampe(LOT, -1.5, 2.0, 2.5, 12.), lampe(LOT, 4.0, 2.0, 2.5, 12.)
    for x, y in ((-3.0, 1.55), (-.9, 1.3), (3.0, 1.45), (5.2, 1.6), (-8.05, 8.3), (-8.05, 11.4)):
        table_ronde(B, x, y, .025, .30, MARBRE, g)
        solide(LOT, (x - .28, y - .28, 0), (x + .28, y + .28, .76))
        if x > -7:
            C_ = ((x - .66, y + .08), (x + .66, y - .05))
        else:
            C_ = ((x, y - .66), (x + .05, y + .66))
        for cx, cy in C_:
            siege(B, cx, cy, x, y, .025)
            assis(cx, cy, x, y, .025)
    for x in (-4.5, 1.0, 6.75):                                   # jardinières et buis qui bornent la terrasse
        B.boite((x - .16, .15, .02), (x + .16, 1.15, .45), BOIS_V)
        for y in (.4, .9):
            feuillage(T, g, (x, y, .68), (.22, .28, .26), 230, [BUIS], (.035, .06))
            feuillage(T, g, (x, y, .82), (.2, .24, .12), 30, [FL_BLANC], (.035, .055))
        solide(LOT, (x - .18, .15, 0), (x + .18, 1.15, .9))
    # chevalet sur le trottoir
    for s in (-1, 1):
        S = local((-6.0, 1.3 + s * .22, 0), 0 if s < 0 else math.pi)
        S.quad([(-.35, -.0, .05), (.35, 0, .05), (.35, .19, 1.0), (-.35, .19, 1.0)], ARDOISINE)
        for x in (-.37, .37):
            S.tube([(x, 0, 0), (x, .2, 1.02)], .025, CERISIER, 6)
        S.tube([(-.37, .2, 1.02), (.37, .2, 1.02)], .025, CERISIER, 6)
        for k, l in enumerate(("Chez Odalie", "Beignets chauds", "Café au lait", "Entrez !")):
            z = .82 - k * .17
            texte(S, l, (0, .19 * (z - .05) / .95 - .02, z), .085 if k else .11, CRAIE, ep=.004)
        ajoute(B, S)
    solide(LOT, (-6.4, 1.0, 0), (-5.6, 1.6, 1.0))
    # galerie de fonte sur la rue transversale : poteaux au bord du trottoir, plancher, garde-corps
    monde(B, (-8.85, 5.9, 4.22), (-7.15, 15.1, 4.34), PLANCHER)
    B.boite((-8.9, 5.85, 4.08), (-8.78, 15.15, 4.36), BOIS_V)
    S = local((-8.82, 0, 0), math.pi / 2)                     # x local = y du monde
    for x in np.linspace(5.95, 15.05, 5):
        S.tube([(x, 0, 0), (x, 0, 4.1)], .05, FER, 10)
        S.tourne(x, 0, [(0, .11), (.4, .08), (.46, .055)], FER, 10)
        S.tube([(x, 0, 4.34), (x, 0, 5.4)], .03, FER, 8)
        for sg in (-1, 1):
            if 5.9 < x + sg * .5 < 15.1:
                dentelle(S, x, 0, 4.08, sg, FER, .8)
    for a in np.linspace(5.95, 15.05, 5)[:-1]:
        garde_fer(S, a + .03, a + 2.245, 0, 4.34, FER)
    ajoute(B, S)
    for y in (5.95, 15.05):
        S = local((0, y, 0))
        garde_fer(S, -8.8, -7.2, 0, 4.34, FER), ajoute(B, S)
    for y in np.arange(6.5, 15, 1.7):
        pot(T, g, -8.45, y, 4.34, .18, .3, g.choice(("fougere", "fleurs")))
    for y in (7.1, 10.0, 12.9):
        S = local((-8.0, y, 3.4))
        S.tube([(0, 0, .82), (0, 0, .5)], .005, FER, 3)
        S.tourne(0, 0, [(.2, .09), (.36, .16)], TERRE, 10)
        for k in range(8):
            palme(S, g, (0, 0, .34), k * .8, .5, .15, FOUGERE, 9)
        ajoute(T, S)
    lampe(LOT, -7.9, 10.0, 3.6, 10.)
    # balcon sur l'avenue, sous les fenêtres de l'étage
    monde(B, (-4.5, 2.55, 4.22), (6.7, 3.25, 4.32), PLANCHER)
    for x in np.arange(-4.3, 6.8, 1.38):
        B.tube([(x, 3.22, 3.6), (x, 2.62, 4.2)], .022, FER, 6), anneau(B, (x, 3.0, 4.0), .1, FER)
    S = local((0, 2.6, 0))
    for a in np.arange(-4.5, 6.6, 1.6):
        garde_fer(S, a, min(a + 1.6, 6.7), 0, 4.32, FER)
    ajoute(B, S)
    # enseignes
    S = paroi(A, Bp)
    texte(S, "CHEZ  ODALIE", (5.7, -EP / 2 - .105, 3.83), .36, OR)
    ajoute(B, S)
    S = paroi(D, E)
    texte(S, "CAFÉ · BEIGNETS · CHICORÉE", (4.6, -EP / 2 - .105, 3.82), .27, OR)
    ajoute(B, S)
    S = paroi(E, A)
    texte(S, "CAFÉ", (math.dist(E, A) / 2, -EP / 2 - .105, 3.82), .34, OR)
    lanterne_mur(S, .22, -EP / 2, 2.75), lanterne_mur(S, math.dist(E, A) - .22, -EP / 2, 2.75)
    ajoute(B, S)
    lampe(LOT, -6.3, 4.1, 2.7, 10.)
    B.tube([(-4.3, 3.2, 3.45), (-4.3, 2.0, 3.45)], .018, FER, 6)
    B.tube([(-4.3, 2.55, 3.45), (-4.3, 2.55, 3.3)], .006, FER, 4)
    B.tube([(-4.3 + .0, 2.55 + .42 * math.cos(t), 2.88 + .42 * math.sin(t)) for t in np.linspace(0, math.tau, 33)], .02, OR, 6)
    for c_, x in ((-math.pi / 2, -4.325), (math.pi / 2, -4.275)):
        S = local((x, 2.55, 2.88), c_)
        S.faces([(.4 * math.cos(t), 0, .4 * math.sin(t)) for t in np.linspace(0, math.tau, 32, endpoint=False)], [tuple(range(32))],
                [[(math.cos(t), math.sin(t)) for t in np.linspace(0, math.tau, 32, endpoint=False)]], VOLET_VERT)
        texte(S, "Chez\nOdalie", (0, -.004, 0), .2, OR, ep=.006)
        ajoute(B, S)
    # arrière-cour : mur de brique, caisses, tonneau, bananier
    for p, q in (((-9, 20), (9, 20)), ((-9, 15.2), (-9, 20)), ((9, 20), (9, 15.2))):
        mur(B, p, q, 0, 2.3, .25, VIEILLE_BRIQUE)
        mur_solide(LOT, p, q, 0, 2.3, .25)
    for x, y, z in ((5.0, 18.9, 0), (5.7, 19.0, 0), (5.3, 18.95, .45)):
        S = local((x, y, z), g.uniform(-.2, .2))
        for k in range(3):
            S.boite((-.3, -.25, .04 + k * .14), (.3, .25, .14 + k * .14), PLANCHER)
        ajoute(B, S)
    B.tourne(3.9, 19.2, [(0, .3), (.2, .36), (.7, .36), (.9, .3)], CERISIER, 16)
    bananier(T, g, -7.3, 18.6, 0, 5), bananier(T, g, 7.6, 18.0, 0, 4)
    lierre(T, g, (-6, 19.85), (2, 19.85), 2.4, 0, 1400, FL_BOUG)


def construit():
    g = random.Random(2024)
    B, V, T = Bois(), Bois(), Bois()
    facade(B, V, A, Bp, [(1.7, 2.3), (7.2, 2.3), (9.85, 1.9)], [(4.45, 1.8)], (1.7, 4.45, 7.2, 9.85))
    facade(B, V, Bp, C, [], [], (2.5, 6.0, 9.3))
    facade(B, V, C, D, [], [], (2.5, 6.9, 11.3))
    facade(B, V, D, E, [(2.3, 2.0), (5.6, 2.0)], [], (1.9, 4.6, 7.3))
    facade(B, V, E, A, [], [(math.dist(E, A) / 2, 1.9)], (math.dist(E, A) / 2,))
    # toit plat et souches
    toit = [(-7.1, 5.75), (-4.65, 3.3), (6.9, 3.3), (6.9, 15.1), (-7.1, 15.1)]
    B.faces([(x, y, H2 + .2) for x, y in toit], [(0, 1, 2, 3, 4)], [[(x, y) for x, y in toit]], ZINC)
    cheminee(B, -5.6, 13.5, H2, H2 + 2.0), cheminee(B, 4.8, 8.0, H2, H2 + 1.8)
    salle(B, V, g)
    terrasse(B, V, T, g)
    vie(LOT, "allees", lieu="cafe", pts=[[-8.0, -1.0], [-8.0, 2.4], [-5.9, 4.6], [-5.0, 5.2], [-5.0, 7.6], [-2.4, 7.6], [-2.4, 10.2], [3.3, 10.2], [3.5, 6.8], [3.4, 4.3], [1.8, 4.2]])
    lieu(LOT, "Chez Odalie", "Odeur de chicorée et de beignets chauds.", -6.6, 2.8, math.pi / 4)
    sortie(LOT, "gd_cafe_bati", B)
    sortie(LOT, "gd_cafe__verre", V)
    sortie(LOT, "gd_cafe_vegetation", T)
    LOTS[LOT]["taille"] = (18, 20)
