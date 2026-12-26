"""« Hôtel Belle Cyprière » (inventé) : hôtel particulier à double galerie, hall meublé où l'on entre, cour et piscine visibles depuis l'avenue.
Lot de 48 x 30 m : la maison à gauche, la piscine à droite."""
from gd_lieux_base import *  # noqa: F403
from gd_lieux_maisons import chapiteau, baie, perron, Maison

LOT = "hotel"
X0, X1, Y0, Y1 = -21.5, 1.5, 8.6, 22.0            # le corps de logis
Z0, Z1, Z2, EP = .68, 5.08, 9.08, .36
CX = -10.0                                          # axe de la porte
PL = (8.2, 8.0, 19.2, 20.5)                         # bassin : x0, y0, x1, y1
ZD = .55                                            # la terrasse de la piscine


def assis(x, y, z, cap, lieu_="piscine"):
    vie(LOT, "assis", p=[x, y, z], cap_rad=cap, lieu=lieu_)


def fauteuil_club(B, x, y, z, a, mat, L=.8, assise=True):
    """Fauteuil ou canapé ; a : direction regardée."""
    S = local((x, y, z), a + math.pi / 2)                     # regard local vers -y
    S.boite((-L / 2, -.38, .14), (L / 2, .36, .32), mat)
    for x_ in (-L / 2 + .07, L / 2 - .07):
        for y_ in (-.32, .3):
            S.tourne(x_, y_, [(0, .018), (.14, .034)], CERISIER, 8)
    n = max(1, round((L - .2) / .62))
    w = (L - .24) / n
    for k in range(n):
        S.boite((-L / 2 + .12 + k * w + .01, -.4, .32), (-L / 2 + .12 + (k + 1) * w - .01, .18, .47), mat)
        S.boite((-L / 2 + .12 + k * w + .03, .14, .47), (-L / 2 + .12 + (k + 1) * w - .03, .34, .92), mat)
    for s in (-1, 1):
        S.boite((s * L / 2 - .12 * (s > 0), -.4, .32), (s * L / 2 + .12 * (s < 0), .36, .6), mat)
        S.tube([(s * (L / 2 - .06), -.4, .6), (s * (L / 2 - .06), .34, .6)], .07, mat, 10)
    S.boite((-L / 2, .3, .32), (L / 2, .42, .86), mat)
    S.tube([(-L / 2 + .06, .36, .88), (L / 2 - .06, .36, .88)], .075, mat, 10)
    if L > 1.2:
        for s in (-1, 1):
            C_ = local((s * (L / 2 - .3), .08, .62), s * .3)
            C_.boite((-.18, -.06, -.14), (.18, .06, .2), VELOURS_OCRE if mat == VELOURS else TOILE_CREME)
            ajoute(S, C_)
    ajoute(B, S)


def table_basse(B, g, x, y, z, w=1.1, d=.6):
    for sx in (-1, 1):
        for sy in (-1, 1):
            B.tube([(x + sx * (w / 2 - .05), y + sy * (d / 2 - .05), z), (x + sx * (w / 2 - .05), y + sy * (d / 2 - .05), z + .4)], .018, LAITON, 8)
    B.boite((x - w / 2, y - d / 2, z + .40), (x + w / 2, y + d / 2, z + .44), MARBRE_GRIS)
    for k in range(3):
        B.boite((x - .32, y - .15 + .01 * k, z + .44 + .03 * k), (x - .05, y + .05, z + .47 + .03 * k), g.choice((TOILE_ROUGE, TOILE_VERTE, TOILE_CREME)))
    pot(B, g, x + .28, y, z + .44, .07, .14, "fleurs", PORCELAINE)


def tapis(B, x, y, z, w, d):
    B.boite((x - w / 2, y - d / 2, z), (x + w / 2, y + d / 2, z + .012), TAPIS_M)
    for e, m in ((.14, TAPIS_OR), (.24, TAPIS_M), (.34, VELOURS)):
        B.boite((x - w / 2 + e, y - d / 2 + e, z + .012 + e * .01), (x + w / 2 - e, y + d / 2 - e, z + .013 + e * .01), m)
    S = local((x, y, z + .018), math.pi / 4)
    S.boite((-d * .2, -d * .2, 0), (d * .2, d * .2, .002), TAPIS_OR), S.boite((-d * .13, -d * .13, .002), (d * .13, d * .13, .004), TAPIS_M), ajoute(B, S)


def tableau(B, g, x, y, z, w, h, cap):
    S = local((x, y, z), cap)
    S.boite((-w / 2 - .09, -.03, -.09), (w / 2 + .09, .02, h + .09), OR)
    S.boite((-w / 2 - .03, -.045, -.03), (w / 2 + .03, -.02, h + .03), CERISIER)
    S.boite((-w / 2, -.052, 0), (w / 2, -.03, h), TOILE1)
    S.boite((-w / 2, -.054, h * .55), (w / 2, -.05, h), TOILE2)
    for k in range(22):
        tache(S, g, g.uniform(-w * .4, w * .4), -.056 - .0002 * k, g.uniform(.08, h * .6), g.uniform(.04, .14), g.uniform(.03, .13), g.choice((TOILE1, TOILE1, NOIR, TOILE2, VELOURS)))
    ajoute(B, S)


def baies_mur(B, V, p, q, baies, portes, mat_int=None, ouvertes=True):
    """Rez-de-chaussée percé : hautes croisées et portes à deux vantaux ouverts."""
    S, SV = paroi(p, q), paroi(p, q)
    troues = [(s - w / 2, s + w / 2, Z0 + .35, Z0 + 3.5) for s, w in baies] + [(s - w / 2, s + w / 2, 0, Z0 + 3.4) for s, w in portes]
    mur(B, p, q, 0, Z1, EP, ENDUIT_BLANC, troues, mi=MUR_HALL if mat_int is None else mat_int)
    mur_solide(LOT, p, q, 0, Z1, EP, troues)
    e = EP / 2
    for s, w in baies:
        vitrage(S, SV, s, Z0 + .35, w, 3.15, EP, BOISERIE, 2, 5)
        volets(S, s, Z0 + .35, w, 3.15, -e, VOLET_VERT)
    for s, w in portes:
        for x in (s - w / 2 - .1, s + w / 2 + .1):
            S.boite((x - .1, -e - .08, Z0), (x + .1, e + .05, Z0 + 3.45), BOISERIE)
        S.boite((s - w / 2, -.05, Z0 + 2.75), (s + w / 2, .05, Z0 + 2.87), BOISERIE)
        vitrage(S, SV, s, Z0 + 2.87, w, .52, EP, BOISERIE, 5, 1, casing=False)
        S.boite((s - w / 2 - .3, -e - .18, Z0 + 3.45), (s + w / 2 + .3, -e, Z0 + 3.65), BOISERIE)
        S.boite((s - w / 2, -e - .1, Z0 - .12), (s + w / 2, e, Z0 + .004), PIERRE)
        if ouvertes:
            battant(S, s - w / 2, .08, Z0 + .01, w / 2, 2.72, math.radians(98), CERISIER, VERRE)
            battant(S, s + w / 2, .08, Z0 + .01, w / 2, 2.72, math.radians(82), CERISIER, VERRE)
    ajoute(B, S), ajoute(V, SV)


def maison_hotel(B, V, T, g):
    cx = (X0 + X1) / 2
    A, Bp, C, D = (X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)
    baies_mur(B, V, A, Bp, [(CX - X0 + d, 1.3) for d in (-8.4, -5.6, -2.9, 2.9, 5.6, 8.4)], [(CX - X0, 2.2)])
    baies_mur(B, V, Bp, C, [(11.0, 1.3)], [(3.0, 1.8), (7.0, 1.8)])
    baies_mur(B, V, C, D, [(3.0, 1.4), (20.0, 1.4)], [])
    baies_mur(B, V, D, A, [(3.0, 1.3), (6.8, 1.3), (10.5, 1.3)], [])
    monde(B, (X0 - EP / 2, Y0 - EP / 2, Z1), (X1 + EP / 2, Y1 + EP / 2, Z2), ENDUIT_BLANC)
    P = [(X0, Y0 - EP / 2), (X1 + EP / 2, Y0), (X1, Y1 + EP / 2), (X0 - EP / 2, Y1)]
    for p, q in (((X0, Y0 - .1), (X1, Y0 - .1)), ((X1 + .1, Y0), (X1 + .1, Y1)), ((X1, Y1 + .1), (X0, Y1 + .1)), ((X0 - .1, Y1), (X0 - .1, Y0))):
        S = paroi(p, q)
        L = math.dist(p, q)
        n = int(L / 2.8)
        for k in range(n):
            baie(S, g, L * (k + .5) / n, Z1 + .45, 1.15, 2.9, VOLET_VERT, g.random() < .3)
        ajoute(B, S)
    # double galerie sur l'avenue, avec retour sur la piscine
    yg, xr = Y0 - 2.8, X1 + 2.4
    for a, b in (((X0 - .2, yg), (xr, Y0)), ((X1, Y0), (xr, Y1 - 3))):
        monde(B, (a[0], a[1], Z0 - .14), (b[0], b[1], Z0), PLANCHER if a[1] == yg else DALLE)
        monde(B, (a[0], a[1], Z1 - .14), (b[0], b[1], Z1), PLANCHER)
        monde(B, (a[0] + .1, a[1] + .1, 0), (b[0] - .1, b[1] - .1, Z0 - .14), BRIQUE)
        solide(LOT, (a[0], a[1], 0), (b[0], b[1], Z0))
    B.boite((X0 - .3, yg - .2, Z1 - .42), (xr + .2, yg + .08, Z1 - .02), BOISERIE)
    B.boite((xr - .08, yg, Z1 - .42), (xr + .2, Y1 - 3, Z1 - .02), BOISERIE)
    B.boite((X0, yg + .1, Z1 - .43), (xr, Y0 - .2, Z1 - .415), PLAFOND)
    xs = [CX + d for d in (-11.3, -8.4, -5.6, -2.0, 2.0, 5.6, 8.4)] + [CX + 11.2, xr - .15]
    for x in xs:
        colonne(B, x, yg + .16, Z0, Z1 - .42, .2)
        chapiteau(B, x, yg + .16, Z1 - .88, .16)
        solide(LOT, (x - .22, yg - .05, Z0), (x + .22, yg + .38, Z1))
    for y in (Y0 + 2.0, Y0 + 6.0, Y1 - 3.2):
        colonne(B, xr - .15, y, Z0, Z1 - .42, .18), solide(LOT, (xr - .35, y - .2, Z0), (xr + .05, y + .2, Z1))
    S = local((0, 0, 0))
    for i, x in enumerate(xs):
        B.tube([(x, yg + .12, Z1), (x, yg + .12, Z2 - .35)], .05, FER, 8)
        B.tourne(x, yg + .12, [(Z1, .11), (Z1 + .25, .09), (Z1 + .3, .05)], FER, 8)
        for s in (-1, 1):
            if 0 <= i + s < len(xs):
                dentelle(B, x, yg + .12, Z2 - .36, s, FER, 1.0)
    for a, b in zip(xs[:-1], xs[1:]):
        garde_fer(B, a + .06, b - .06, yg + .12, Z1, FER, 1.0)
        garde_fer(B, a, b, yg + .12, Z2 - .28, FER, .3)
        m = (a + b) / 2
        B.tube([(m, yg + .45, Z1 - .45), (m, yg + .45, Z1 - 1.0)], .005, FER, 3)
        B.tourne(m, yg + .45, [(Z1 - 1.3, .12), (Z1 - 1.08, .22)], TERRE, 12)
        for k in range(11):
            palme(T, g, (m, yg + .45, Z1 - 1.05), k * .6, .65, .22, FOUGERE, 10)
    S = local((xr - .12, 0, 0), math.pi / 2)
    ys = [yg + .1, Y0 + 2.0, Y0 + 6.0, Y1 - 3.2]
    for a, b in zip(ys[:-1], ys[1:]):
        garde_fer(S, a, b, 0, Z1, FER, 1.0)
    for y in ys[1:]:
        S.tube([(y, 0, Z1), (y, 0, Z2 - .35)], .05, FER, 8)
    ajoute(B, S)
    B.boite((X0 - .3, yg - .2, Z2 - .34), (xr + .2, Y0, Z2), BOISERIE)
    B.boite((X1, Y0, Z2 - .34), (xr + .2, Y1 - 3, Z2), BOISERIE)
    corniche(B, X0, X1, Y0, Y1, Z2 + .35)
    monde(B, (X0, Y0 - .2, Z2), (X1, Y1, Z2 + .25), ENDUIT_BLANC)
    toit_croupe(B, X0, X1, Y0, Y1, Z2 + .45, 3.0, ARDOISE, .35)
    for d in (-6.5, 0, 6.5):
        lucarne(B, CX + d, Y0 + .9, Z2 + 1.1, ARDOISE)
    for x in (X0 + 1.5, X1 - 1.5):
        cheminee(B, x, (Y0 + Y1) / 2, Z2 + 1.0, Z2 + 4.6)
    # fronton-enseigne au-dessus de la porte
    monde(B, (CX - 3.6, yg - .1, Z2), (CX + 3.6, yg + .2, Z2 + .95), ENDUIT_BLANC)
    B.boite((CX - 3.75, yg - .18, Z2 + .95), (CX + 3.75, yg + .28, Z2 + 1.08), BOISERIE)
    pan(B, [(CX - 2.2, yg - .12, Z2 + 1.08), (CX + 2.2, yg - .12, Z2 + 1.08), (CX, yg - .12, Z2 + 1.75)], BOISERIE)
    texte(B, "HÔTEL BELLE CYPRIÈRE", (CX, yg - .115, Z2 + .5), .46, OR, ep=.03)
    # escalier d'entrée et lanternes
    M = Maison(LOT, 3)
    M.B, M.T = B, T
    perron(M, CX, yg, Z0, 3.6, PIERRE)
    for d in (-1.75, 1.75):
        lanterne_mur(B, CX + d, Y0 - EP / 2, Z0 + 2.4)
        lampe(LOT, CX + d, Y0 - .8, Z0 + 2.4, 16.)
        pot(T, g, CX + d * 1.5, yg + .6, Z0, .34, .6, "buis", CHAUX)
    for d in (-8.4, -4.2, 4.2, 8.4):
        x, y = CX + d, Y0 - 1.3
        table_ronde(B, x, y, Z0, .3, MARBRE, g)
        solide(LOT, (x - .3, y - .3, Z0), (x + .3, y + .3, Z0 + .75))
        for s in (-1, 1):
            chaise(B, x + s * .68, y, Z0, -s * math.pi / 2, BOISERIE)
            if d * s > 0:
                assis(x + s * .68, y, Z0 + .47, math.pi if s > 0 else 0., "hotel")
        B.tube([(x, yg + .9, Z1 - .45), (x, yg + .9, Z1 - .9)], .006, FER, 3)
        lanterne(B, x, yg + .9, Z1 - 1.1)
        lampe(LOT, x, yg + .9, Z1 - 1.1, 10.)


def hall(B, V, T, g):
    a, b, c, d = X0 + EP / 2, Y0 + EP / 2, X1 - EP / 2, Y1 - EP / 2
    H = Z1 - .12
    # sol de marbre en damier posé en diagonale, plafond mouluré
    monde(B, (a, b, 0), (c, d, Z0 - .004), MARBRE)
    pas = .62
    for i in range(int((c - a) / pas) + 1):
        for j in range(int((d - b) / pas) + 1):
            x0, y0 = a + i * pas, b + j * pas
            x1, y1 = min(c, x0 + pas), min(d, y0 + pas)
            if (i + j) % 2 and x1 - x0 > .05 and y1 - y0 > .05:
                B.quad([(x0, y0, Z0), (x1, y0, Z0), (x1, y1, Z0), (x0, y1, Z0)], MARBRE_GRIS)
    solide(LOT, (a - .2, b - .2, 0), (c + .2, d + .2, Z0))
    B.quad([(a, b, H), (a, d, H), (c, d, H), (c, b, H)], ENDUIT_BLANC)
    for p, q in (((a, b), (c, b)), ((c, b), (c, d)), ((c, d), (a, d)), ((a, d), (a, b))):
        B.poutre((*p, H - .1), (*q, H - .1), .3, .2, BOISERIE), B.poutre((*p, H - .28), (*q, H - .28), .16, .08, OR)
    for x in (CX - 7, CX, CX + 7):
        for r in (.95, .72):
            anneau_plat(B, x, 13.5, H - .03, r, BOISERIE)
        lustre(B, x, 13.5, H - .02, .7, 10)
        lampe(LOT, x, 13.5, H - 1.15, 40., "int")
    # lambris
    for p, q in (((c, b), (c, d)), ((c, d), (a, d)), ((a, d), (a, b))):
        S = paroi(p, q)
        L = math.dist(p, q)
        portes = [(b + .0, b + 0)] if False else []
        for x in np.arange(.1, L - .1, 1.05):
            if p == (c, b) and (1.8 < x + .5 < 4.4 or 5.8 < x + .5 < 8.4):
                continue
            w = min(1.0, L - x - .1)
            S.boite((x, .0, Z0), (x + w, .03, Z0 + .18), CERISIER), S.boite((x, .0, Z0 + .98), (x + w, .06, Z0 + 1.06), CERISIER)
            S.boite((x + .08, .0, Z0 + .28), (x + w - .08, .035, Z0 + .88), CERISIER)
        ajoute(B, S)
    # arches de brique au fond
    for x in (CX - 4.2, CX, CX + 4.2):
        A = np.linspace(math.pi, 0, 17)
        F = [(x - 1.35, d - .03, Z0)] + [(x + 1.35 * math.cos(t), d - .03, Z0 + 2.55 + 1.0 * math.sin(t)) for t in A] + [(x + 1.35, d - .03, Z0)]
        B.faces(F, [tuple(range(len(F)))], [[(p[0], p[2]) for p in F]], VIEILLE_BRIQUE)
        B.tube([(x - 1.42, d - .08, Z0)] + [(x + 1.42 * math.cos(t), d - .08, Z0 + 2.55 + 1.07 * math.sin(t)) for t in A] + [(x + 1.42, d - .08, Z0)], .1, BOISERIE, 8)
        tableau(B, g, x, d - .08, Z0 + 1.65, 1.35, 1.0, 0.)
        lanterne_mur(B, x + 2.1, d - .02, Z0 + 2.2)
    # réception : comptoir de merisier, marbre, casier à clefs, sonnette, lampe, registre
    rx, ry = CX - 8.2, 17.6
    B.boite((rx - 1.7, ry, Z0), (rx + 1.7, ry + .7, Z0 + 1.08), CERISIER)
    B.boite((rx - 1.8, ry - .1, Z0 + 1.08), (rx + 1.8, ry + .78, Z0 + 1.14), MARBRE)
    for x in np.arange(rx - 1.55, rx + 1.3, .72):
        B.boite((x, ry - .03, Z0 + .18), (x + .6, ry, Z0 + .9), CERISIER)
        anneau(B, (x + .3, ry - .045, Z0 + .54), .2, LAITON, .012, 20)
    solide(LOT, (rx - 1.8, ry - .1, Z0), (rx + 1.8, ry + .8, Z0 + 1.15))
    texte(B, "RÉCEPTION", (rx, ry - .045, Z0 + .99), .1, OR)
    B.tourne(rx + .5, ry + .05, [(Z0 + 1.14, .07), (Z0 + 1.155, .065), (Z0 + 1.2, .04), (Z0 + 1.215, .008), (Z0 + 1.235, .012)], LAITON, 14)
    for s in (-1, 1):
        B.boite((rx - .5 + s * .01, ry + .12, Z0 + 1.14), (rx - .5 + s * .24, ry + .46, Z0 + 1.165), TOILE_CREME)
    B.tourne(rx + 1.3, ry + .3, [(Z0 + 1.14, .11), (Z0 + 1.17, .02), (Z0 + 1.42, .016)], LAITON, 10)
    B.tourne(rx + 1.3, ry + .3, [(Z0 + 1.42, .17), (Z0 + 1.58, .09)], VERT_ROUILLE, 14)
    lampe(LOT, rx + 1.3, ry + .2, Z0 + 1.45, 6., "int")
    B.boite((rx - 1.5, d - .14, Z0 + 1.3), (rx + 1.5, d - .02, Z0 + 2.6), CERISIER)
    for i in range(9):
        for j in range(4):
            x, z = rx - 1.38 + i * .34, Z0 + 1.38 + j * .3
            B.boite((x - .13, d - .15, z), (x + .13, d - .14, z + .24), NOIR)
            if g.random() < .65:
                B.tube([(x, d - .17, z + .2), (x, d - .17, z + .09)], .008, LAITON, 6), anneau(B, (x, d - .17, z + .06), .03, LAITON, .007, 10)
            elif g.random() < .5:
                B.boite((x - .08, d - .18, z + .01), (x + .07, d - .16, z + .15), TOILE_CREME)
    vie(LOT, "debout", p=[rx, ry + 1.5, Z0], cap_rad=-math.pi / 2, lieu="hotel")
    vie(LOT, "debout", p=[rx + .3, ry - .8, Z0], cap_rad=math.pi / 2, lieu="hotel")
    # salon de velours, à gauche et à droite de l'entrée
    for sx, m1, m2 in ((CX - 7.2, VELOURS, VELOURS_OCRE), (CX + 5.6, VELOURS_OCRE, VELOURS)):
        y = 12.2
        tapis(B, sx, y, Z0, 4.2, 3.2)
        fauteuil_club(B, sx, y + 1.35, Z0 + .012, -math.pi / 2, m1, 2.3)
        for s in (-1, 1):
            fauteuil_club(B, sx + s * 1.75, y - .1, Z0 + .012, math.pi if s > 0 else 0., m2, .85)
            assis(sx + s * 1.7, y - .1, Z0 + .48, math.pi if s > 0 else 0., "hotel")
            solide(LOT, (sx + s * 1.75 - .45, y - .55, Z0), (sx + s * 1.75 + .45, y + .35, Z0 + .5))
        assis(sx - .5, y + 1.28, Z0 + .48, -math.pi / 2, "hotel")
        table_basse(B, g, sx, y, Z0 + .012)
        solide(LOT, (sx - 1.15, y + .95, Z0), (sx + 1.15, y + 1.75, Z0 + .5)), solide(LOT, (sx - .55, y - .3, Z0), (sx + .55, y + .3, Z0 + .45))
    # guéridon central et son bouquet
    B.tourne(CX, 13.5, [(Z0, .4), (Z0 + .05, .36), (Z0 + .12, .1), (Z0 + .7, .08), (Z0 + .76, .7), (Z0 + .8, .7), (Z0 + .801, .02)], CERISIER, 28)
    B.tourne(CX, 13.5, [(Z0 + .8, .13), (Z0 + .92, .2), (Z0 + 1.15, .09), (Z0 + 1.22, .14)], PORCELAINE, 18)
    for _ in range(60):
        q = (CX + g.gauss(0, .2), 13.5 + g.gauss(0, .2), Z0 + 1.45 + g.gauss(0, .14))
        B.tube([(CX, 13.5, Z0 + 1.15), q], .004, GAZON, 3)
        feuillage(B, g, q, (.05, .05, .04), 12, [g.choice((FL_BLANC, FL_BLANC, FL_ROSE, FL_MAUVE))], (.035, .06))
    feuillage(B, g, (CX, 13.5, Z0 + 1.35), (.3, .3, .18), 90, [MAGNOLIA], (.08, .13))
    solide(LOT, (CX - .7, 12.8, Z0), (CX + .7, 14.2, Z0 + .8))
    # grand escalier le long du mur de gauche
    n, xa, xb, y0e = 19, a + .05, a + 1.9, 10.6
    for k in range(n):
        y, z = y0e + k * .31, Z0 + (H - Z0) * (k + 1) / n
        B.boite((xa, y, z - .06), (xb + .05, y + .34, z), CERISIER)
        B.boite((xa, y + .3, Z0 + max(0, (H - Z0) * k / n - .25)), (xb, y + .34, z), BOISERIE)
        B.boite((xa + .45, y, z), (xb - .4, y + .345, z + .012), TAPIS_M)
        B.tube([(xb - .06, y + .17, z), (xb - .06, y + .17, z + .9)], .018, FER, 6)
        anneau(B, (xb - .06, y + .17, z + .45), .08, LAITON, .008, 10) if k % 2 else None
    for x in (xa + .04, xb):                                    # limons
        B.poutre((x, y0e + .1, Z0 + .02), (x, y0e + n * .31 + .1, H - .08), .07, .34, BOISERIE)
    B.tube([(xb - .06, y0e + .17, Z0 + .95), (xb - .06, y0e + n * .31, H + .85)], .045, CERISIER, 8)
    B.tourne(xb - .06, y0e, [(Z0, .09), (Z0 + 1.1, .07), (Z0 + 1.16, .12), (Z0 + 1.26, .09), (Z0 + 1.32, .003)], CERISIER, 12)
    solide(LOT, (xa, y0e, Z0), (xb, y0e + n * .31, Z0 + 3.0))
    # bar au fond à droite
    bx = CX + 8.3
    B.boite((bx - 1.6, 18.3, Z0), (bx + 2.2, 18.9, Z0 + 1.08), CERISIER), B.boite((bx - 1.7, 18.2, Z0 + 1.08), (bx + 2.3, 18.95, Z0 + 1.14), MARBRE_GRIS)
    for x in np.arange(bx - 1.55, bx + 2.15, .11):
        B.tube([(x, 18.28, Z0 + .12), (x, 18.28, Z0 + 1.0)], .035, CERISIER, 8)
    B.tube([(bx - 1.6, 18.15, Z0 + .22), (bx + 2.2, 18.15, Z0 + .22)], .025, LAITON, 8)
    assis(bx, 17.7, Z0 + .82, math.pi / 2, "hotel")
    solide(LOT, (bx - 1.7, 18.1, Z0), (bx + 2.3, 19.0, Z0 + 1.15))
    B.boite((bx - 1.6, d - .06, Z0 + 1.2), (bx + 2.2, d - .03, Z0 + 2.9), MIROIR)
    for z in (Z0 + 1.2, Z0 + 1.75, Z0 + 2.3):
        B.boite((bx - 1.6, d - .34, z), (bx + 2.2, d - .05, z + .03), LAITON)
        for x in np.arange(bx - 1.45, bx + 2.1, .16):
            bouteille(B, x, d - .2, z + .03, g.choice((TOILE1, CAFE_BRUN, CUIVRE, TOILE2, VERT_ROUILLE, PORCELAINE)), g.uniform(.24, .36))
    for x in (bx - 1.0, bx, bx + 1.0):
        B.tourne(x, 17.7, [(Z0, .2), (Z0 + .04, .03), (Z0 + .72, .026), (Z0 + .74, .17), (Z0 + .82, .16), (Z0 + .825, .01)], LAITON, 14)
        tasse(B, x + .2, 18.45, Z0 + 1.14)
    vie(LOT, "debout", p=[bx + .3, 19.8, Z0], cap_rad=-math.pi / 2, lieu="hotel")
    # horloge, chariot à bagages, plantes
    hx = a + .35
    B.boite((hx - .2, 9.4, Z0), (hx + .15, 10.0, Z0 + 2.1), CERISIER)
    B.boite((hx - .24, 9.36, Z0 + 2.1), (hx + .19, 10.04, Z0 + 2.2), CERISIER)
    S = local((hx + .156, 9.7, Z0 + 1.75), math.pi / 2)
    S.faces([(.2 * math.cos(t), 0, .2 * math.sin(t)) for t in np.linspace(0, math.tau, 24, endpoint=False)], [tuple(range(24))], [[(0, 0)] * 24], PORCELAINE)
    S.poutre((0, -.01, 0), (0, -.01, .15), .012, .006, NOIR), S.poutre((0, -.012, 0), (.1, -.012, -.02), .016, .006, NOIR), ajoute(B, S)
    lx, ly = CX + 2.6, 9.8
    B.boite((lx - .55, ly - .32, Z0 + .18), (lx + .55, ly + .32, Z0 + .25), TAPIS_M)
    for s in (-1, 1):
        B.tube([(lx + s * .52, ly, Z0 + .2), (lx + s * .52, ly, Z0 + 1.35), (lx + s * .25, ly, Z0 + 1.65), (lx, ly, Z0 + 1.68)], .022, LAITON, 8)
        for t in (-1, 1):
            B.tourne(lx + s * .45, ly + t * .26, [(Z0 + .0, .05), (Z0 + .1, .07), (Z0 + .18, .02)], NOIR, 10)
    for dx, dz, w, h, m in ((-.1, .25, .42, .28, CERISIER), (.15, .53, .3, .22, TOILE_VERTE), (.28, .25, .18, .45, TOILE_ROUGE)):
        B.boite((lx + dx - w, ly - .24, Z0 + dz), (lx + dx + w * .6, ly + .24, Z0 + dz + h), m)
        B.tube([(lx + dx - .08, ly, Z0 + dz + h), (lx + dx - .05, ly, Z0 + dz + h + .06), (lx + dx + .05, ly, Z0 + dz + h + .06), (lx + dx + .08, ly, Z0 + dz + h)], .012, NOIR, 6)
    solide(LOT, (lx - .6, ly - .35, Z0), (lx + .6, ly + .35, Z0 + 1.2))
    for x, y in ((a + .5, b + .55), (c - .55, b + .55), (CX - 2.1, d - .6), (CX + 2.1, d - .6), (c - .55, 19.6), (a + 2.6, 19.8)):
        pot(B, g, x, y, Z0, .3, .55, "buis" if x > CX else "fougere", CUIVRE)
        for k in range(8):
            palme(B, g, (x, y, Z0 + .6), k * .8 + x, .75, .85, PALME, 12)
    for y, cap in ((10.0, math.pi / 2), (17.0, -math.pi / 2)):
        tableau(B, g, a + .02 if cap > 0 else c - .02, y, Z0 + 1.5, 1.1, 1.3, cap)
    vie(LOT, "allees", lieu="hotel", pts=[[CX, -1.0], [CX, Y0 - 1.0], [CX, 11.0], [CX - 2.6, 13.5], [CX - 2.6, 16.2], [CX + 2.6, 16.2], [CX + 2.6, 16.2], [c - 2.0, 16.2], [c - 2.0, 11.6], [c + 1.4, 11.6], [3.4, 11.6], [3.4, 13.0], [PL[0] - 1.4, 13.0]])


def anneau_plat(B, x, y, z, r, mat):
    B.tube([(x + r * math.cos(t), y + r * math.sin(t), z) for t in np.linspace(0, math.tau, 33)], .035, mat, 6)


N_TRANSAT = 0


def transat(B, g, x, y, z, a):
    """a : direction des pieds (le dormeur regarde par là)."""
    S = local((x, y, z), a)                                    # x local vers les pieds
    for s in (-.34, .34):
        S.poutre((-.95, s, .3), (1.0, s, .3), .05, .07, CERISIER)
        for u in (-.75, .75):
            S.poutre((u, s, 0), (u, s, .3), .06, .06, CERISIER)
    S.boite((-.35, -.33, .33), (1.0, .33, .43), TOILE_BLANCHE)
    S.poutre((-.35, 0, .38), (-.95, 0, .82), .66, .09, TOILE_BLANCHE)
    S.tube([(-.78, -.24, .78), (-.78, .24, .78)], .08, TOILE_CREME if g.random() < .5 else TOILE_VERTE, 10)
    if g.random() < .55:
        S.boite((.25, -.34, .43), (.7, .34, .445), g.choice((TOILE_ROUGE, TOILE_VERTE, MOSAIQUE)))
    ajoute(B, S)
    global N_TRANSAT
    N_TRANSAT += 1
    if N_TRANSAT % 2:
        vie(LOT, "transats", p=[x, y, z + .45], cap_rad=a)
    solide_o(LOT, x, y, z, z + .45, 1.0, .36, a)


def parasol(B, x, y, z, m1, m2):
    B.tourne(x, y, [(z, .28), (z + .06, .25), (z + .09, .04)], PIERRE, 16)
    B.tube([(x, y, z), (x, y, z + 2.45)], .025, BOISERIE, 8)
    R, zb, zt = 1.35, z + 2.05, z + 2.5
    for k in range(10):
        a, b = k * math.tau / 10, (k + 1) * math.tau / 10
        p, q = (x + R * math.cos(a), y + R * math.sin(a), zb), (x + R * math.cos(b), y + R * math.sin(b), zb)
        m = m1 if k % 2 else m2
        B.faces([p, q, (x, y, zt)], [(0, 1, 2)], [((0, 0), (1, 0), (.5, 1))], m)
        B.faces([(q[0], q[1], zb - .006), (p[0], p[1], zb - .006), (x, y, zt - .012)], [(0, 1, 2)], [((0, 0), (1, 0), (.5, 1))], m)
        B.faces([p, (p[0], p[1], zb - .14), (q[0], q[1], zb - .14), q], [(0, 1, 2, 3)], [((0, 1), (0, 0), (1, 0), (1, 1))], m)
        B.tube([(x, y, zt - .05), (p[0], p[1], zb - .01)], .008, BOISERIE, 4)
    B.tourne(x, y, [(zt, .04), (zt + .06, .05), (zt + .13, .004)], LAITON, 8)
    solide(LOT, (x - .1, y - .1, z), (x + .1, y + .1, z + 2.2))


def piscine(B, V, T, g):
    x0, y0, x1, y1 = PL
    X_, Y_ = (4.0, 23.6), (2.4, 29.6)
    # terrasse de pierre autour du bassin
    for a, b in (((X_[0], Y_[0]), (X_[1], y0)), ((X_[0], y1), (X_[1], Y_[1])), ((X_[0], y0), (x0, y1)), ((x1, y0), (X_[1], y1))):
        monde(B, (a[0], a[1], 0), (b[0], b[1], ZD), DALLE)
        solide(LOT, (a[0], a[1], 0), (b[0], b[1], ZD))
    monde(B, (xr_(), Y0, 0), (X_[0], Y1 - 3, ZD), DALLE), solide(LOT, (xr_(), Y0, 0), (X_[0], Y1 - 3, ZD))
    # bassin : fond et parois de mosaïque, lignes sombres, degrés, eau
    monde(B, (x0, y0, .02), (x1, y1, .06), MOSAIQUE)
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2                        # médaillon de mosaïque au fond : une fleur de lotus
    for r, z, m in ((2.3, .062, MOSAIQUE2), (2.05, .063, MARBRE), (1.85, .064, MOSAIQUE)):
        B.faces([(mx + r * math.cos(t), my + r * math.sin(t), z) for t in np.linspace(0, math.tau, 40, endpoint=False)], [tuple(range(40))],
                [[(math.cos(t), math.sin(t)) for t in np.linspace(0, math.tau, 40, endpoint=False)]], m)
    for k in range(8):
        a = k * math.tau / 8
        c, s_ = math.cos(a), math.sin(a)
        B.faces([(mx, my, .066), (mx + 1.1 * c + .35 * s_, my + 1.1 * s_ - .35 * c, .066), (mx + 1.75 * c, my + 1.75 * s_, .066), (mx + 1.1 * c - .35 * s_, my + 1.1 * s_ + .35 * c, .066)],
                [(0, 1, 2, 3)], [((0, 0), (1, 0), (1, 1), (0, 1))], MOSAIQUE2 if k % 2 else MARBRE)
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        S = paroi(a, b)
        L = math.dist(a, b)
        S.quad([(0, .012, .06), (L, .012, .06), (L, .012, ZD - .1), (0, .012, ZD - .1)], MOSAIQUE)
        for k, x in enumerate(np.arange(.08, L - .1, .17)):
            S.boite((x, .012, ZD - .1), (x + .15, .03, ZD), MOSAIQUE2 if k % 2 else MOSAIQUE)
        ajoute(B, S)
    for k, (dx, h) in enumerate(((1.0, .38), (1.45, .22))):
        monde(B, (x0, y0, .06), (x0 + dx, y0 + 2.6, h), MARBRE)
        solide(LOT, (x0, y0, 0), (x0 + dx, y0 + 2.6, h))
    solide(LOT, (x0, y0, -.1), (x1, y1, .06))
    V.quad([(x0, y0, ZD - .09), (x1, y0, ZD - .09), (x1, y1, ZD - .09), (x0, y1, ZD - .09)], EAU)
    vie(LOT, "eau", min=[x0, y0], max=[x1, y1], z=ZD - .09)
    for a, b in (((x0 - .42, y0 - .42), (x1 + .42, y0 + .03)), ((x0 - .42, y1 - .03), (x1 + .42, y1 + .42)), ((x0 - .42, y0 + .03), (x0 + .03, y1 - .03)), ((x1 - .03, y0 + .03), (x1 + .42, y1 - .03))):
        monde(B, (a[0], a[1], ZD), (b[0], b[1], ZD + .05), MARBRE)
    for x in (x1 - 1.3,):                                       # échelle chromée
        for s in (-.25, .25):
            B.tube([(x + s, y1 - .18, .1), (x + s, y1 - .14, ZD + .7), (x + s, y1 + .02, ZD + .85), (x + s, y1 + .3, ZD + .7), (x + s, y1 + .32, ZD)], .022, CHROME, 8)
        for z in (.18, .32):
            B.poutre((x - .25, y1 - .18, z), (x + .25, y1 - .18, z), .08, .025, CHROME)
    for x in (x0 + 3, x0 + 8):                                  # jets arqués
        B.tube([(x, y0 - .25, ZD + .05), (x, y0 + .2, ZD + .55), (x, y0 + .8, ZD + .55), (x, y0 + 1.3, ZD - .08)], [.012, .012, .009, .005], PORCELAINE, 5)
        B.tourne(x, y0 - .25, [(ZD + .03, .05), (ZD + .09, .035)], LAITON, 10)
    B.boite((x0 + .1, y1 - 1.2, .06), (x0 + .35, y1 - .9, .1), LAITON)
    # ballon
    B.tourne(14.8, 16.5, [(ZD - .18 + .2 * (1 - math.cos(t)), .2 * math.sin(t) + .002) for t in np.linspace(0, math.pi, 9)], TOILE_ROUGE, 14)
    # transats et parasols
    for i, y in enumerate(np.arange(9.0, 20.5, 2.25)):
        transat(B, g, x1 + 2.0, y + .1 * math.sin(i * 3), ZD, math.pi + g.uniform(-.08, .08))
        if i % 2 == 0 and i < 4 + 1:
            parasol(B, x1 + 2.6, y + 1.12, ZD, TOILE_ROUGE, TOILE_BLANCHE)
            B.tourne(x1 + 1.6, y + 1.12, [(ZD, .16), (ZD + .03, .02), (ZD + .42, .02), (ZD + .45, .24), (ZD + .47, .24)], MARBRE, 16)
            B.tourne(x1 + 1.55, y + 1.05, [(ZD + .47, .035), (ZD + .6, .042)], TOILE2, 10)
    for i, x in enumerate(np.arange(x0 + .8, x1, 2.0)):
        transat(B, g, x, y1 + 1.9, ZD, -math.pi / 2 + g.uniform(-.08, .08))
    parasol(B, x0 + 1.8, y1 + 2.3, ZD, TOILE_VERTE, TOILE_CREME), parasol(B, x0 + 7.8, y1 + 2.3, ZD, TOILE_VERTE, TOILE_CREME)
    for x, y in ((6.2, 6.2), (10.0, 4.8), (14.0, 4.8), (18.0, 4.8)):
        table_ronde(B, x, y, ZD, .36, MARBRE, g)
        solide(LOT, (x - .35, y - .35, ZD), (x + .35, y + .35, ZD + .75))
        for s in (-1, 1):
            chaise(B, x + s * .7, y, ZD, -s * math.pi / 2, BOISERIE)
            if s < 0 or x > 12:
                assis(x + s * .7, y, ZD + .47, math.pi if s > 0 else 0.)
    # pavillon-bar au fond
    px0, px1, py0, py1 = 6.0, 13.0, 25.6, 29.2
    for x in (px0, px0 + 2.33, px0 + 4.66, px1):
        colonne(B, x, py0, ZD, ZD + 2.9, .12), colonne(B, x, py1 - .2, ZD, ZD + 2.9, .12)
    B.boite((px0 - .3, py0 - .3, ZD + 2.9), (px1 + .3, py1, ZD + 3.15), BOISERIE)
    toit_croupe(B, px0, px1, py0, py1 - .2, ZD + 3.16, 1.1, VERT_ROUILLE, .35)
    B.boite((px0 + 1, 27.0, ZD), (px1 - 1, 27.6, ZD + 1.05), BOISERIE), B.boite((px0 + .9, 26.9, ZD + 1.05), (px1 - .9, 27.65, ZD + 1.11), CERISIER)
    for x in np.arange(px0 + 1.1, px1 - 1.1, .12):
        B.tube([(x, 26.98, ZD + .08), (x, 26.98, ZD + .98)], .04, PLANCHER, 6)
    solide(LOT, (px0 + .9, 26.9, ZD), (px1 - .9, 27.65, ZD + 1.1))
    for x in np.arange(px0 + 1.4, px1 - 1.2, .4):
        bouteille(B, x, 27.45, ZD + 1.11, g.choice((TOILE1, CUIVRE, TOILE2, VERT_ROUILLE)), g.uniform(.24, .32))
    for x in (px0 + 2, px0 + 3.5, px0 + 5):
        B.tourne(x, 26.4, [(ZD, .2), (ZD + .04, .03), (ZD + .7, .026), (ZD + .74, .17), (ZD + .8, .15), (ZD + .805, .01)], CERISIER, 14)
        assis(x, 26.4, ZD + .8, math.pi / 2)
    vie(LOT, "debout", p=[9.5, 28.3, ZD], cap_rad=-math.pi / 2, lieu="piscine")
    lampe(LOT, 9.5, 26.6, ZD + 2.6, 14.)
    # étagère à serviettes
    for z in (.3, .75, 1.2):
        B.boite((14.4, 28.6, ZD + z), (16.0, 29.1, ZD + z + .04), CERISIER)
        for x in np.arange(14.55, 15.9, .28):
            B.tube([(x, 28.65, ZD + z + .14), (x, 29.0, ZD + z + .14)], .1, TOILE_BLANCHE, 10)
    for x in (14.42, 15.98):
        B.boite((x - .03, 28.6, ZD), (x + .03, 29.1, ZD + 1.3), CERISIER)
    solide(LOT, (14.4, 28.6, ZD), (16.0, 29.1, ZD + 1.3))
    # palmiers en bacs, haies, bougainvillées, guirlandes
    for x, y in ((21.9, 4.2), (22.0, 11.5), (22.0, 17.6), (21.9, 24.2), (18.0, 26.8), (5.2, 23.0), (21.5, 28.2)):
        B.boite((x - .55, y - .55, ZD), (x + .55, y + .55, ZD + .45), CHAUX)
        B.boite((x - .62, y - .62, ZD + .45), (x + .62, y + .62, ZD + .52), PIERRE)
        palmier(T, g, x, y, g.uniform(4.6, 6.2), ZD + .5)
        for k in range(14):
            touffe(T, g, x + g.uniform(-.4, .4), y + g.uniform(-.4, .4), ZD + .5, .25, g.choice((GAZON, FOUGERE)), 18)
        solide(LOT, (x - .6, y - .6, ZD), (x + .6, y + .6, ZD + 2.5))
    for x, y in ((5.0, 4.0), (5.0, 8.5), (20.5, 28.6), (4.9, 28.4)):
        pot(T, g, x, y, ZD, .36, .65, "buis", CHAUX)
    mur(B, (23.8, 1.5), (23.8, 29.8), 0, 2.6, .28, ENDUIT_BLANC), mur(B, (23.8, 29.8), (1.5, 29.8), 0, 2.6, .28, ENDUIT_BLANC)
    mur_solide(LOT, (23.8, 1.5), (23.8, 29.8), 0, 2.6, .28), mur_solide(LOT, (23.8, 29.8), (1.5, 29.8), 0, 2.6, .28)
    B.poutre((23.8, 1.5, 2.65), (23.8, 29.8, 2.65), .4, .1, VIEILLE_BRIQUE), B.poutre((23.8, 29.8, 2.65), (1.5, 29.8, 2.65), .4, .1, VIEILLE_BRIQUE)
    lierre(T, g, (23.55, 5), (23.55, 29), 2.6, 0, 5200, FL_BOUG)
    lierre(T, g, (23.0, 29.5), (15.5, 29.5), 2.6, 0, 1600, FL_BOUG)
    for y in (6.5, 11.5, 16.5, 21.5):
        guirlande(T, g, (4.2, y, 3.9), (23.6, y + 2.2, 3.2), pend=.5)
    for x, y in ((4.2, 6.5), (4.2, 11.5), (4.2, 16.5), (4.2, 21.5)):
        B.tube([(x, y, ZD), (x, y, 3.95)], .04, FER, 8), solide(LOT, (x - .08, y - .08, ZD), (x + .08, y + .08, 2.5))
    for x, y in ((14., 6.0), (21., 14.), (12., 24.)):
        lampe(LOT, x, y, 3.0, 14.)
    # degrés depuis le jardin de devant
    escalier(B, LOT, 5.2, 7.2, Y_[0] - .9, Y_[0], .02, ZD, PIERRE)
    vie(LOT, "allees", lieu="piscine", pts=[[6.2, -1.0], [6.2, 3.0], [8.2, 3.4], [8.2, 6.8], [PL[0] - 1.4, 8.0], [PL[0] - 1.4, 21.1], [19.9, 21.1], [19.9, 7.0], [8.2, 6.8], [8.2, 3.4], [6.2, 3.0]])
    for x, y, a_ in ((7.0, 14.0, 0.), (19.9, 21.6, math.pi), (10.5, 21.2, -math.pi / 2)):
        vie(LOT, "debout", p=[x, y, ZD], cap_rad=a_, lieu="piscine")


def xr_():
    return X1 + 2.4


def jardin_devant(B, T, g):
    monde(B, (-24, 0, -.2), (4.0, 30, .02), HERBE)
    monde(B, (4.0, 0, -.2), (24, 2.4, .02), HERBE), monde(B, (4.0, 2.4, -.2), (24, 30, 0.), BETON) if False else None
    monde(B, (23.6, 2.4, -.2), (24, 30, .02), HERBE)
    for x, l in ((CX, 2.0), (6.2, 1.2)):
        monde(B, (x - l, -.05, -.01), (x + l, 5.2 if x < 0 else 2.0, .03), PAVE)
    for a, b in ((-23.9, CX - 2.1), (CX + 2.1, 5.0), (7.4, 23.9)):
        grille(B, g, (a, .08), (b, .08), 1.55, .42)
        solide(LOT, (a, -.1, 0), (b, .25, 1.6))
        if b < 6:
            haie(T, g, a + .2, b - .2, .75, .75, .55)
    grille(B, g, (23.8, 1.5), (23.8, .1), 1.55, .3)
    for x in (CX - 2.1, CX + 2.1, 5.0, 7.4):
        monde(B, (x - .3, -.24, 0), (x + .3, .4, 2.1), VIEILLE_BRIQUE)
        B.boite((x - .38, -.32, 2.1), (x + .38, .48, 2.24), PIERRE)
        B.boite((x - .11, -.03, 2.24), (x + .11, .19, 2.52), AMPOULE)
        for sx in (-1, 1):
            for sy in (-1, 1):
                B.tube([(x + sx * .13, .08 + sy * .13, 2.22), (x + sx * .14, .08 + sy * .14, 2.55)], .012, FER, 4)
        B.tourne(x, .08, [(2.55, .24), (2.68, .08), (2.75, .02)], FER, 4)
        lampe(LOT, x, -.3, 2.4, 9.)
    S = local((CX - 2.1, -.26, 1.45))
    S.boite((-.27, -.015, -.2), (.27, .01, .2), LAITON)
    for k, (l, t) in enumerate((("HÔTEL", .085), ("Belle Cyprière", .065), ("— 1856 —", .05))):
        texte(S, l, (0, -.02, .1 - k * .11), t, NOIR, ep=.004)
    ajoute(B, S)
    for a, b in ((-22.8, CX - 2.6), (CX + 2.6, 2.8)):           # parterres
        for y in (1.7, 3.7):
            haie(T, g, a, b, y, .42, .34)
        for x in np.arange(a + .5, b - .3, .9):
            arbuste(T, g, x, 2.7, .3, .55, g.choice((FL_ROSE, FL_BLANC, FL_MAUVE, FL_ROUGE)))
    for x, y in ((-22.4, 6.0), (2.6, 4.4)):
        palmier(T, g, x, y, 6.0)
        solide(LOT, (x - .2, y - .2, 0), (x + .2, y + .2, 3))
    for y in np.arange(10, 29, 3.0):
        bananier(T, g, -23.0, y, 0, 3)
    for x in np.arange(-20, 2, 3.4):
        arbuste(T, g, x, 25.0 + g.uniform(-1, 1), .6, 1.4, g.choice(FLEURS))
    for p, q in (((-23.9, 29.9), (-23.9, .1)), ((1.5, 29.9), (-23.9, 29.9))):
        mur(B, p, q, 0, 2.2, .24, VIEILLE_BRIQUE), mur_solide(LOT, p, q, 0, 2.2, .24)
    copie(LOT, "chene5", -20.0, 26.0, 0, 1.2, .55)


def construit():
    g = random.Random(1856)
    B, V, T, P = Bois(), Bois(), Bois(), Bois()
    PV = Bois()
    maison_hotel(B, V, T, g)
    H = Bois()
    hall(H, V, T, g)
    piscine(P, PV, T, g)
    jardin_devant(B, T, g)
    lieu(LOT, "Belle Cyprière Hotel", "Le hall sent la cire et le jasmin.", CX, 1.5, math.pi / 2)
    lieu(LOT, "Hotel Pool", "Sous les palmiers, l'eau bouge à peine.", 6.2, 4.0, math.pi / 2)
    sortie(LOT, "gd_hotel_bati", B)
    sortie(LOT, "gd_hotel_hall", H)
    sortie(LOT, "gd_hotel__verre", V)
    sortie(LOT, "gd_hotel_piscine", P)
    sortie(LOT, "gd_hotel_eau__verre", PV)
    sortie(LOT, "gd_hotel_vegetation", T)
    LOTS[LOT]["taille"] = (48, 30)
