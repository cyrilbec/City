"""Cimetière clos à caveaux hors sol : mur d'enceinte et fours muraux, caveaux blanchis et écaillés, allées de coquilles, grille, croix, fleurs.
Noms et dates inventés. Lot de 42 x 36 m, entrée en y = 0."""
from gd_lieux_base import *  # noqa: F403

LOT, L, P = "cimetiere", 42., 36.
NOMS_F = ["VAUTRIN", "AUBÉPINE", "LACOUR-MIRAL", "DELORNE", "BEAUSOLEIL", "THIBAUDEAU", "MARIVAUX", "CHANTEREL", "ROUSSELANGE", "PERRAULIN", "DUCHÊNAIE", "SAINT-AUBRAY",
          "FONTENELLE", "GARIDEL", "MONTELUNE", "OUVRARD", "BELLECOUR", "HAUTEROCHE", "LIVAUDAIS-ROY", "CASTAGNIER"]
PRENOMS = ["Marie", "Joseph", "Eulalie", "Armand", "Céleste", "Théophile", "Odile", "Lucien", "Zélie", "Ernest", "Philomène", "Augustin"]


def plaque(B, g, x, y, z, w, h, nom, cap=0.):
    """Plaque de marbre gravée, face vers -y avant rotation."""
    S = local((x, y, z), cap)
    S.boite((-w / 2 - .035, -.012, -.035), (w / 2 + .035, .03, h + .035), PIERRE)
    S.boite((-w / 2, -.028, 0), (w / 2, .02, h), MARBRE if g.random() < .75 else MARBRE_GRIS)
    for sx in (-1, 1):
        for zz in (.05, h - .05):
            S.tube([(sx * (w / 2 - .05), -.035, zz), (sx * (w / 2 - .05), -.02, zz)], .014, ROUILLE, 8)
    texte(S, "FAMILLE" if h > .6 else "", (0, -.031, h * .87), w * .085, NOIR, ep=.004)
    texte(S, nom, (0, -.031, h * .74), min(w * .13, w * 1.35 / len(nom)), NOIR, ep=.004)
    n = max(1, min(4, int((h - .25) / .13)))
    for k, an in enumerate(sorted(g.randint(1821, 1902) for _ in range(n))):
        texte(S, f"{PRENOMS[(int(an) + 5 * k) % len(PRENOMS)]}  {an} - {an + g.randint(2, 79)}", (0, -.031, h * .60 - k * h * .135), w * .058, NOIR, ep=.004)
    ajoute(B, S)


def vase(B, g, x, y, z):
    B.tourne(x, y, [(z, .05), (z + .03, .035), (z + .16, .065), (z + .22, .055), (z + .24, .07)], MARBRE_GRIS if g.random() < .5 else TERRE, 12)
    fl = g.choice((FL_BLANC, FL_BLANC, FL_ROSE, FL_ROUGE, FL_JAUNE, FL_MAUVE))
    for _ in range(9):
        dx, dy, h = g.uniform(-.09, .09), g.uniform(-.09, .09), g.uniform(.33, .46)
        B.tube([(x, y, z + .2), (x + dx, y + dy, z + h)], .004, GAZON, 3)
        feuillage(B, g, (x + dx, y + dy, z + h), (.035, .035, .025), 9, [fl], (.022, .038))
    feuillage(B, g, (x, y, z + .27), (.09, .09, .05), 18, [BUIS], (.04, .07))


def bougie(B, x, y, z):
    B.tourne(x, y, [(z, .028), (z + .09, .028), (z + .092, .01)], CIRE_B, 8)
    B.tourne(x, y, [(z + .095, .006), (z + .115, .010), (z + .14, .001)], AMPOULE, 6)


def croix(B, x, y, z, h, mat):
    if mat == FER:
        for sx in (-.02, .02):
            B.tube([(x + sx, y, z), (x + sx, y, z + h)], .011, FER, 5)
        for zz in (h * .66, h * .70):
            B.tube([(x - h * .28, y, z + zz), (x + h * .28, y, z + zz)], .011, FER, 5)
        anneau(B, (x, y, z + h * .68), h * .13, FER)
        for px, pz in ((x, z + h + .03), (x - h * .30, z + h * .68), (x + h * .30, z + h * .68)):
            anneau(B, (px, y, pz), .035, FER, .009, 9)
    else:
        B.boite((x - .055, y - .045, z), (x + .055, y + .045, z + h), mat)
        B.boite((x - h * .28, y - .043, z + h * .62), (x + h * .28, y + .043, z + h * .62 + .11), mat)
        B.boite((x - .14, y - .1, z), (x + .14, y + .1, z + .09), mat)


def usure(B, g, x0, x1, y0, z0, z1, n, brique=True):
    """Enduit tombé, fissures et mousse sur la face avant d'un caveau (y = y0, regard vers -y)."""
    for _ in range(n):
        x, z = g.uniform(x0 + .18, x1 - .18), g.uniform(z0 + .12, z1 - .15) if g.random() < .5 else g.uniform(z0 + .08, z0 + .4)
        rx, rz = g.uniform(.08, .24), g.uniform(.05, .2)
        if brique:
            tache(B, g, x, y0 - .004, z, rx * 1.18, rz * 1.22, CHAUX_GRISE)
            tache(B, g, x, y0 - .008, z, rx, rz, VIEILLE_BRIQUE)
    for _ in range(g.randint(1, 3)):
        fissure(B, g, g.uniform(x0 + .15, x1 - .15), y0 - .01, g.uniform(z0 + .5, z1), g.uniform(.25, .8))
    for _ in range(int((x1 - x0) * 14)):
        x = g.uniform(x0, x1)
        feuillage(B, g, (x, y0 - .02, z0 + g.uniform(0, .07)), (.07, .02, .05), 9, [MOUSSE], (.015, .035))


def caveau(B, V, g, x, y, cap, genre, nom):
    """Caveau posé en (x, y), face vers -y puis tourné de `cap`. L'origine est au milieu de la face avant."""
    S, F = local((x, y, 0), cap), local((x, y, 0), cap)
    w, d = g.uniform(1.45, 1.9), g.uniform(2.1, 2.5)
    h = g.uniform(1.55, 2.05)
    mat = g.choice((CHAUX, CHAUX, CHAUX, CHAUX_GRISE, CHAUX_OCRE, CHAUX_ROSEE))
    x0, x1 = -w / 2, w / 2
    S.boite((x0 - .16, -.16, -.05), (x1 + .16, d + .16, .14), BETON if g.random() < .5 else PIERRE)
    S.boite((x0 - .08, -.08, .14), (x1 + .08, d + .08, .30), mat)
    if genre == "table":                                     # sarcophage bas, dalle de marbre et grille
        h = .95
        monde(S, (x0 + .08, .05, .30), (x1 - .08, d - .05, h), mat)
        S.boite((x0 - .02, -.04, h), (x1 + .02, d + .04, h + .09), MARBRE)
        S.boite((x0 + .2, .2, h + .09), (x1 - .2, d - .2, h + .14), MARBRE)
        plaque(S, g, 0, .045, .38, w * .62, .46, nom)
        croix(S, 0, d - .22, h + .14, .7, MARBRE)
    else:
        monde(S, (x0, 0, .30), (x1, d, h), mat)
        for sx in (x0, x1):                                  # pilastres
            S.boite((sx - .08, -.05, .30), (sx + .08, .06, h - .02), mat)
            S.boite((sx - .11, -.08, h - .16), (sx + .11, .08, h - .06), mat)
        for k, (e, zz) in enumerate(((.07, 0), (.16, .08), (.10, .17))):
            S.boite((x0 - e, -e, h + zz), (x1 + e, d + e, h + zz + .09), mat if k != 1 else (CHAUX_GRISE if mat != CHAUX_GRISE else CHAUX))
        zt = h + .26
        if genre == "fronton":
            zf = zt + w * .30
            for yy, o in ((-.06, 1), (d + .06, -1)):
                pan(S, [(x0 - .08, yy, zt), (x1 + .08, yy, zt), (0, yy, zf)][::o], mat)
            pan(S, [(x0 - .14, -.1, zt), (0, -.1, zf + .05), (0, d + .1, zf + .05), (x0 - .14, d + .1, zt)][::-1], mat)
            pan(S, [(0, -.1, zf + .05), (x1 + .14, -.1, zt), (x1 + .14, d + .1, zt), (0, d + .1, zf + .05)][::-1], mat)
            for s in (-1, 1):
                S.poutre((s * (w / 2 + .14), -.09, zt + .02), (0, -.09, zf + .06), .07, .07, mat)
            anneau(S, (0, -.085, zt + w * .11), .09, mat, .022)
            croix(S, 0, .1, zf + .02, g.uniform(.5, .8), g.choice((FER, MARBRE)))
        elif genre == "voute":
            A = np.linspace(0, math.pi, 13)
            Q = [(-w / 2 * math.cos(a), zt + w * .34 * math.sin(a)) for a in A]
            for (xa, za), (xb, zb) in zip(Q[:-1], Q[1:]):
                pan(S, [(xa, 0, za), (xa, d, za), (xb, d, zb), (xb, 0, zb)][::-1], mat)
            for yy, o in ((0, 1), (d, -1)):
                S.faces([(a, yy, b) for a, b in Q][::o], [tuple(range(len(Q)))], [[(a, b) for a, b in Q][::o]], mat)
            S.tube([(a, -.03, b) for a, b in Q], .045, mat, 8)
            croix(S, 0, .12, zt + w * .34, g.uniform(.45, .7), FER)
        else:                                                # attique à gradins et urnes
            S.boite((x0 + .2, .1, zt), (x1 - .2, d - .1, zt + .22), mat)
            S.boite((x0 + .42, .25, zt + .22), (x1 - .42, d - .25, zt + .40), mat)
            for sx in (x0 + .05, x1 - .05):
                S.tourne(sx, .08, [(zt, .08), (zt + .05, .04), (zt + .16, .12), (zt + .27, .09), (zt + .33, .03), (zt + .4, .05), (zt + .45, .002)], mat, 12)
            croix(S, 0, .35, zt + .40, .65, g.choice((FER, MARBRE)))
        wp = w * .66
        plaque(S, g, 0, -.012, .42, wp, h - .68, nom)
        A = np.linspace(0, math.pi, 11)
        S.tube([(-wp * .62 * math.cos(a), -.04, h - .22 + .17 * math.sin(a)) for a in A], .035, mat, 6)
    usure(S, g, x0, x1, 0 if genre != "table" else .05, .30, h, g.randint(2, 6))
    for k in range(g.randint(0, 2)):                        # flancs : enduit tombé
        for sx, c in ((x0 - .006, -math.pi / 2), (x1 + .006, math.pi / 2)):
            tache(S, g, sx, g.uniform(.4, d - .4), g.uniform(.45, max(.5, h - .3)), g.uniform(.15, .35), g.uniform(.1, .28), VIEILLE_BRIQUE, c)
    if g.random() < .7:
        vase(F, g, g.choice((-1, 1)) * (w * .42), -.28, .14)
    if g.random() < .3:
        vase(F, g, g.choice((-1, 1)) * (w * .22), -.3, .14)
    if g.random() < .25:
        for k in range(g.randint(1, 4)):
            bougie(F, -.2 + .13 * k, -.25 + g.uniform(-.04, .04), .14)
    for _ in range(g.randint(2, 7)):                       # herbes au pied, fougères dans les joints
        touffe(F, g, g.uniform(x0 - .2, x1 + .2), g.choice((-.2, d + .2, g.uniform(0, d))) if g.random() < .5 else -.18, .02, g.uniform(.07, .16), g.choice((GAZON, GAZON, MOUSSE)), 26)
    if g.random() < .35 and genre != "table":
        px = g.choice((x0, x1))
        for k in range(5):
            palme(F, g, (px, g.uniform(.3, d - .3), h + .22), g.uniform(0, 6.28), .3, .12, FOUGERE, 10)
    if genre == "table" or g.random() < .22:                # enclos de fer rouillé
        a, b, c = x0 - .34, x1 + .34, -.55
        e = d + .3
        for p0, p1 in (((a, c), (-.38, c)), ((.38, c), (b, c)), ((b, c), (b, e)), ((b, e), (a, e)), ((a, e), (a, c))):
            n = max(1, int(math.dist(p0, p1) / .14))
            for k in range(n + 1):
                px, py = p0[0] + (p1[0] - p0[0]) * k / n, p0[1] + (p1[1] - p0[1]) * k / n
                S.tube([(px, py, .02), (px + g.uniform(-.008, .008), py, .66)], .008, ROUILLE, 4)
                S.tourne(px, py, [(.66, .01), (.69, .022), (.75, .001)], ROUILLE, 5)
            for zz in (.16, .58):
                S.poutre((*p0, zz), (*p1, zz), .022, .018, ROUILLE)
    ajoute(B, S), ajoute(V, F)


def fours(B, V, g, p, q, cap, epais=.0):
    """Trois rangs de fours muraux contre le mur, de p à q ; face vers l'allée."""
    Lg = math.dist(p, q)
    n = int(Lg / 1.12)
    w = Lg / n
    S, F = local((*p, 0), cap), local((*p, 0), cap)
    prof = .9
    S.boite((-.05, -.06, -.05), (Lg + .05, prof, .16), PIERRE)
    monde(S, (0, 0, .16), (Lg, prof, 2.62), CHAUX_GRISE)
    S.boite((-.08, -.12, 2.62), (Lg + .08, prof + .05, 2.74), VIEILLE_BRIQUE)
    S.boite((-.04, -.07, 2.74), (Lg + .04, prof, 2.84), CHAUX)
    for i in range(n):
        cx = (i + .5) * w
        for k in range(3):
            z0 = .28 + k * .78
            ha, lw = .42, w * .76
            A = np.linspace(math.pi, 0, 9)
            arc = [(cx + lw / 2 * math.cos(a), z0 + ha + .2 * math.sin(a)) for a in A]
            forme = [(cx - lw / 2, z0), (cx + lw / 2, z0)] + arc[::-1][:]
            r = g.random()
            mat = MARBRE if r < .42 else (VIEILLE_BRIQUE if r < .62 else (MARBRE_GRIS if r < .7 else CHAUX))
            S.faces([(a, -.014, b) for a, b in forme], [tuple(range(len(forme)))], [[(a, b) for a, b in forme]], mat)
            S.tube([(cx - lw / 2, -.02, z0)] + [(a, -.02, b) for a, b in arc] + [(cx + lw / 2, -.02, z0)], .035, VIEILLE_BRIQUE if g.random() < .45 else CHAUX, 6)
            S.boite((cx - lw / 2 - .05, -.09, z0 - .06), (cx + lw / 2 + .05, 0, z0), PIERRE)
            if mat in (MARBRE, MARBRE_GRIS):
                texte(S, g.choice(NOMS_F), (cx, -.019, z0 + .43), .075, NOIR, ep=.004)
                an = g.randint(1830, 1899)
                texte(S, f"{g.choice(PRENOMS)}\n{an} - {an + g.randint(3, 70)}", (cx, -.019, z0 + .23), .055, NOIR, ep=.004)
            if g.random() < .09:
                vase(F, g, cx + g.uniform(-.2, .2), -.09, z0)
        if g.random() < .45:
            tache(S, g, i * w + g.uniform(-.1, .1), -.02, g.uniform(.3, 2.4), g.uniform(.1, .3), g.uniform(.08, .25), VIEILLE_BRIQUE)
        if g.random() < .5:
            touffe(F, g, cx + g.uniform(-.4, .4), -.14, .02, g.uniform(.08, .17), GAZON, 30)
        if g.random() < .14:
            for k in range(7):
                palme(F, g, (i * w, -.05, g.uniform(2.6, 2.85)), -math.pi / 2 + g.uniform(-1.2, 1.2), .34, .1, FOUGERE, 10)
    ajoute(B, S), ajoute(V, F)


def construit():
    g = random.Random(1841)
    B, V = Bois(), Bois()
    X0, X1 = -L / 2, L / 2
    # sol : terre et herbe rase, allées de coquilles concassées
    monde(B, (X0, 0, -.2), (X1, P, .02), HERBE)
    for a, b in (((-1.5, -.1), (1.5, P - 1.4)), ((X0 + 1.3, 11.2), (X1 - 1.3, 13.4)), ((X0 + 1.3, 23.0), (X1 - 1.3, 25.4)), ((X0 + 1.3, 1.2), (X1 - 1.3, 2.6))):
        monde(B, (a[0], a[1], -.02), (b[0], b[1], .03), GRAVIER)
        for _ in range(int((b[0] - a[0]) * (b[1] - a[1]) * 7)):
            x, y = g.uniform(a[0], b[0]), g.uniform(a[1], b[1])
            r = g.uniform(.012, .034)
            B.tourne(x, y, [(.028, r), (.028 + r * .5, r * .55)], g.choice((CHAUX, SUCRE, BETON)), 5)
    for s in (-1, 1):
        for y in np.arange(.2, P - 1.6, .42):
            x = s * (1.56 + g.uniform(-.03, .03))
            B.boite((x - .06, y, -.02), (x + .06, y + .38, .09 + g.uniform(-.02, .02)), VIEILLE_BRIQUE)
            if g.random() < .5:
                touffe(V, g, x + s * .1, y + g.random() * .4, .02, g.uniform(.05, .11), GAZON, 16)
    # enceinte
    for p, q in (((X0, P), (X0, 0)), ((X1, P), (X0, P)), ((X1, 0), (X1, P))):
        mur(B, p, q, -.1, 2.95, .34, CHAUX, mi=CHAUX_GRISE)
        B.poutre((*p, 3.0), (*q, 3.0), .46, .12, VIEILLE_BRIQUE)
    # côtés : face vers l'intérieur
    fours(B, V, g, (X0 + 1.05, 10.9), (X0 + 1.05, 3.0), -math.pi / 2)
    fours(B, V, g, (X0 + 1.05, 22.7), (X0 + 1.05, 13.7), -math.pi / 2)
    fours(B, V, g, (X0 + 1.05, P - 1.3), (X0 + 1.05, 25.7), -math.pi / 2)
    fours(B, V, g, (X1 - 1.05, 3.0), (X1 - 1.05, 10.9), math.pi / 2)
    fours(B, V, g, (X1 - 1.05, 13.7), (X1 - 1.05, 22.7), math.pi / 2)
    fours(B, V, g, (X1 - 1.05, 25.7), (X1 - 1.05, P - 1.3), math.pi / 2)
    fours(B, V, g, (X0 + 1.1, P - 1.07), (-2.1, P - 1.07), 0.)
    fours(B, V, g, (2.1, P - 1.07), (X1 - 1.1, P - 1.07), 0.)
    # façade sur la rue : muret blanchi à piliers, grille au-dessus, portail ouvert sous son arc
    for a, b in ((X0, -1.75), (1.75, X1)):
        mur(B, (a, 0), (b, 0), -.1, .95, .36, CHAUX, mi=CHAUX_GRISE)
        B.boite((a, -.24, .95), (b, .24, 1.04), PIERRE)
        for x in np.arange(a + .09, b, .14):
            B.tube([(x, 0, 1.04), (x, 0, 2.25)], .011, FER, 5)
            B.tourne(x, 0, [(2.25, .012), (2.30, .030), (2.41, .002)], FER, 6)
        for zz in (1.16, 2.1):
            B.poutre((a, 0, zz), (b, 0, zz), .035, .035, FER)
        for x in np.arange(a + .3, b - .2, .84):
            anneau(B, (x, 0, 1.92), .13, FER)
        for x in np.linspace(a, b, int((b - a) / 3.4) + 1):
            monde(B, (x - .24, -.26, -.1), (x + .24, .26, 2.45), CHAUX)
            B.boite((x - .31, -.33, 2.45), (x + .31, .33, 2.56), PIERRE)
            B.tourne(x, 0, [(2.56, .2), (2.66, .12), (2.82, .17), (2.95, .08), (3.05, .002)], CHAUX, 12)
        for _ in range(9):
            x = g.uniform(a + .5, b - .5)
            for yy, c in ((-.186, 0.), (.186, math.pi)):
                r, h = g.uniform(.12, .4), g.uniform(.08, .25)
                z = g.uniform(.12, .65)
                tache(B, g, x, yy, z, r, h, VIEILLE_BRIQUE, c)
    for s in (-1, 1):
        x = s * 1.75
        monde(B, (x - .36, -.36, -.1), (x + .36, .36, 3.0), CHAUX)
        for z, e in ((.0, .42), (2.55, .42), (3.0, .46)):
            B.boite((x - e, -e, z), (x + e, e, z + .14), PIERRE)
        B.tourne(x, 0, [(3.14, .28), (3.3, .2), (3.45, .28), (3.62, .14), (3.75, .002)], CHAUX, 14)
        lanterne_mur(B, x, -.36, 2.2)
        lampe(LOT, x, -.8, 2.2, 14.)
        S = local((s * 1.36, .02, 0), math.radians(78 * -s))         # vantaux ouverts vers l'intérieur
        larg = 1.34
        for k in range(12):
            px = -s * (.04 + k * larg / 12)
            top = 2.15 + .45 * (k / 11)
            S.tube([(px, 0, .14), (px, 0, top)], .012, FER, 5)
            S.tourne(px, 0, [(top, .012), (top + .045, .03), (top + .14, .002)], FER, 6)
        for zz in (.2, 1.15, 2.0):
            S.poutre((0, 0, zz), (-s * larg, 0, zz), .045, .045, FER)
        for k in range(4):
            anneau(S, (-s * (.2 + .31 * k), 0, 1.575), .14, FER)
        ajoute(B, S)
    A = np.linspace(0, math.pi, 25)
    for dz, r in ((0, .030), (.52, .034)):
        B.tube([(-1.45 * math.cos(a), 0, 3.0 + dz + .55 * math.sin(a)) for a in A], r, FER, 6)
    for a in np.linspace(.12, math.pi - .12, 13):
        B.tube([(-1.45 * math.cos(a), 0, 3.0 + .55 * math.sin(a)), (-1.45 * math.cos(a), 0, 3.52 + .55 * math.sin(a))], .010, FER, 4)
    B.boite((-1.3, -.025, 3.56), (1.3, .025, 3.92), NOIR)
    texte(B, "CIMETIÈRE SAINTE-ROSELINE", (0, -.032, 3.74), .15, OR)
    croix(B, 0, 0, 4.07, .75, FER)
    # caveaux : deux rangs de part et d'autre, dos à dos, devant leur allée
    noms = NOMS_F[:]
    g.shuffle(noms)
    k = 0
    rangs = [(3.4, 0.), (10.6, math.pi), (14.0, 0.), (22.3, math.pi), (26.0, 0.)]
    for y, cap in rangs:
        for s in (-1, 1):
            x = s * 3.0
            while abs(x) < L / 2 - 3.6:
                genre = g.choice(("fronton", "fronton", "voute", "gradins", "gradins", "table"))
                cx, cy = x + g.uniform(-.1, .1), y + g.uniform(-.15, .15) + (g.uniform(0, .3) if cap == 0 else -g.uniform(0, .3))
                caveau(B, V, g, cx, cy, cap + g.uniform(-.025, .025), genre, noms[k % len(noms)])
                solide(LOT, (cx - 1.0, cy - .1 if cap == 0 else cy - 2.5, 0), (cx + 1.0, cy + 2.5 if cap == 0 else cy + .1, 1.3 if genre == "table" else 2.3))
                k += 1
                x += s * g.uniform(2.5, 2.9)
    # tombeau de société au bout de l'allée
    S = local((0, P - 3.6, 0), 0)
    monde(S, (-1.9, 0, .1), (1.9, 2.2, 3.0), CHAUX)
    S.boite((-2.1, -.2, -.05), (2.1, 2.4, .12), PIERRE)
    for e, z in ((.08, 3.0), (.2, 3.1), (.12, 3.22)):
        S.boite((-1.9 - e, -e, z), (1.9 + e, 2.2 + e, z + .11), CHAUX if e != .2 else CHAUX_GRISE)
    pan(S, [(-2.0, -.14, 3.33), (2.0, -.14, 3.33), (0, -.14, 4.15)], CHAUX)
    pan(S, [(-2.1, -.2, 3.33), (0, -.2, 4.2), (0, 2.3, 4.2), (-2.1, 2.3, 3.33)][::-1], CHAUX_GRISE)
    pan(S, [(0, -.2, 4.2), (2.1, -.2, 3.33), (2.1, 2.3, 3.33), (0, 2.3, 4.2)][::-1], CHAUX_GRISE)
    for i in range(3):
        for j in range(2):
            x, z = -1.18 + i * 1.18, .5 + j * 1.0
            plaque(S, g, x, -.015, z, .82, .68, g.choice(NOMS_F))
    for x in (-1.82, -.59, .59, 1.82):
        S.boite((x - .09, -.08, .12), (x + .09, .02, 2.85), CHAUX)
        S.boite((x - .13, -.11, 2.85), (x + .13, .02, 3.0), PIERRE)
    texte(S, "SOCIÉTÉ DE SECOURS DES TROIS CYPRÈS", (0, -.09, 2.68), .15, NOIR)
    texte(S, "1858", (0, -.16, 3.62), .24, NOIR)
    croix(S, 0, .1, 4.18, 1.0, MARBRE)
    usure(S, g, -1.9, 1.9, 0, .15, 3.0, 9)
    for x in (-1.6, -.5, .7, 1.55):
        vase(V, g, x, P - 3.9, .12)
    ajoute(B, S)
    # bancs, pots, herbes folles, deux palmiers et un crêpe myrte au fond des allées
    for x, y, a in ((-17.6, 12.3, -math.pi / 2), (17.6, 12.3, math.pi / 2), (-17.6, 24.2, -math.pi / 2), (17.6, 24.2, math.pi / 2)):
        banc(B, x, y, .03, a, 1.6)
        solide(LOT, (x - .35, y - .8, 0), (x + .35, y + .8, .48))
        vie(LOT, "assis", p=[x, y, .48], cap_rad=0. if x < 0 else math.pi, lieu="cimetiere")
    for s in (-1, 1):
        pot(V, g, s * 2.5, .75, .02, .25, .45, "buis", CHAUX)
        for y in (12.3, 24.2):
            palmier(V, g, s * 14.5, y + .7, 5.2)
            solide(LOT, (s * 14.5 - .2, y + .5, 0), (s * 14.5 + .2, y + .9, 3.))
        for k in range(30):
            a = g.uniform(0, math.tau)
            touffe(V, g, g.uniform(X0 + 1.3, X1 - 1.3), g.choice((2.9, 11.0, 13.6, 22.8, 25.6, P - 1.5)) + g.uniform(-.2, .2), .02, g.uniform(.06, .15), GAZON, 22)
    for _ in range(1100):
        x, y = g.uniform(X0 + .5, X1 - .5), g.uniform(.4, P - .5)
        if abs(x) > 1.7 and not 11.2 < y < 13.4 and not 23.0 < y < 25.4:
            touffe(V, g, x, y, .01, g.uniform(.05, .11), g.choice((GAZON, GAZON, MOUSSE)), 10)
    # collisions : enceinte, fours, façade, piliers, tombeau de société
    for a, b in (((X0, 0), (X0 + 1.1, P)), ((X1 - 1.1, 0), (X1, P)), ((X0, P - 1.1), (X1, P)), ((X0, -.2), (-1.4, .2)), ((1.4, -.2), (X1, .2))):
        solide(LOT, (*a, 0), (*b, 2.9))
    solide(LOT, (-2.0, P - 3.75, 0), (2.0, P - 1.3, 3.3))
    for x, y, e in ((-20.3, 1.2, .5), (20.3, 1.2, .4)):
        copie(LOT, "chene5", x, y + 29.5, 0, x, e)
    vie(LOT, "allees", lieu="cimetiere", pts=[[0, -1.0], [0, 12.3], [-16, 12.3], [0, 12.3], [0, 24.2], [-16, 24.2], [0, 24.2], [0, 30.5]])
    vie(LOT, "allees", lieu="cimetiere", pts=[[0, 1.9], [16, 1.9], [0, 1.9], [0, 12.3], [16, 12.3], [0, 12.3]])
    for x, y, a in ((-6.0, 1.9, math.pi / 2), (5.0, 12.0, -math.pi / 2), (-1.1, 31.0, math.pi / 2)):
        vie(LOT, "debout", p=[x, y, .03], cap_rad=a, lieu="cimetiere")
    lieu(LOT, "Cimetière Sainte-Roseline", "Les caveaux blanchis, à l'ombre du portail.", 0, -2.0, math.pi / 2)
    lampe(LOT, 0, P - 4.6, 2.0, 10.)
    sortie(LOT, "gd_cim_bati", B)
    sortie(LOT, "gd_cim_vegetation", V)
    LOTS[LOT]["taille"] = (L, P)
