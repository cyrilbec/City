"""Tramway des avenues (inventé, à la manière des anciens tramways de bois de La Nouvelle-Orléans), appelé par gd_export.py.
Repère de la voiture : x le long de la voie (double, symétrique), z = 0 au sol du terre-plein ; plancher à z = 0,92, deux plates-formes ouvertes sur les côtés.
Maillages : gd_tram (caisse, bogies), gd_tram_int (banquettes, laiton, lampes), gd_tram_vitres__verre, gd_tram_perche (posée et retournée par le greffon)."""
import math

import numpy as np

PL = .92                      # plancher
W = 2.6
XS, XB = 5.4, 7.05            # fin de la salle, bout de la plate-forme
PORTE = (5.5, 6.45)           # marchepieds de plate-forme
BOITES, SIEGES = [], []


def rivet(B, x, y, z, s, mat, r=.013):
    """Tête de rivet sur une paroi en y (s : côté)."""
    P = [(x - r, y, z), (x, y, z - r), (x + r, y, z), (x, y, z + r)]
    c = (x, y + s * r * .8, z)
    for a, b in zip(P, P[1:] + P[:1]):
        V = [a, b, c] if s < 0 else [b, a, c]
        B.faces(V, [(0, 1, 2)], [[(0, 0), (1, 0), (.5, 1)]], mat)


def roue(T, B, x, y, z, r):
    s = 1 if y > 0 else -1
    B.tube([(x, y - .05, z), (x, y + .05, z)], r, T.ACIER, 24)
    B.tube([(x, y - s * .06, z), (x, y - s * .05, z)], r + .035, T.ACIER, 24)
    for k in range(8):
        a = k * math.tau / 8
        B.poutre((x + .06 * math.cos(a), y + s * .06, z + .06 * math.sin(a)), (x + (r - .05) * math.cos(a), y + s * .06, z + (r - .05) * math.sin(a)), .035, .02, T.FER_VERT, haut=(0, 1, 0))
    B.tube([(x, y, z), (x, y + s * .1, z)], .065, T.LAITON, 12)


def caisse(T, B, V):
    bt = T.TRAM_VERT
    # bogies : longerons, boîtes d'essieu, ressorts, roues à rayons
    for x in (-4.3, 4.3):
        for y in (-.86, .86):
            B.boite((x - 1.15, y - .05, .36), (x + 1.15, y + .05, .52), T.NOIR_MAT)
            for dx in (-.68, .68):
                roue(T, B, x + dx, y * .87, .085 + .33, .33)
                B.boite((x + dx - .12, y - .08, .34), (x + dx + .12, y + .08, .5), T.FER_VERT)
            for dx in (-.22, .22):
                B.tube([(x + dx + .07 * math.cos(a), y + .07 * math.sin(a), .46 + .022 * a / math.tau) for a in np.linspace(0, 7 * math.tau, 90)], .012, T.ACIER, 4)
        for dx in (-.68, .68):
            B.tube([(x + dx, -.75, .415), (x + dx, .75, .415)], .045, T.ACIER, 8)
        B.boite((x - .3, -.8, .46), (x + .3, .8, .62), T.NOIR_MAT)
    # châssis et plancher
    B.boite((-XS - .1, -W / 2 + .02, .66), (XS + .1, W / 2 - .02, .88), T.TRAM_ROUGE)
    B.boite((-XS, -W / 2 + .06, .86), (XS, W / 2 - .06, PL), T.CHENE_V)
    for s in (-1, 1):
        y = s * W / 2
        # flanc : panneaux verts bordés de filets crème et de rivets
        B.boite((-XS, min(y - s * .06, y), .86), (XS, max(y - s * .06, y), 1.72), bt)
        for x in np.arange(-XS, XS - .5, .9):
            for z in (.98, 1.62):
                B.boite((x + .08, y - .006, z), (x + .82, y + s * .006 + .006 * 0, z + .014), T.TRAM_CREME) if s > 0 else B.boite((x + .08, y - .006, z), (x + .82, y + .006, z + .014), T.TRAM_CREME)
            for xx in (x + .08, x + .806):
                B.boite((xx, y - .006, .98), (xx + .014, y + .006, 1.634), T.TRAM_CREME)
        for x in np.arange(-XS + .03, XS, .09):
            rivet(B, x, y + s * .004, .90, s, bt), rivet(B, x, y + s * .004, 1.69, s, bt)
        for x in np.arange(-XS + .9, XS - .4, .9):
            for z in np.arange(.98, 1.66, .09):
                rivet(B, x, y + s * .004, z, s, bt, .011)
        B.boite((-XS - .05, y - .09, 1.72), (XS + .05, y + .09, 1.775), T.BOIS_TRAM)
        # baies : montants rivetés, châssis de bois, imposte ambrée cintrée
        X = np.linspace(-XS, XS, 13)
        for x in X:
            B.boite((x - .065, y - .055, 1.775), (x + .065, y + .025 if s > 0 else y + .055, 2.95), bt)
            for z in np.arange(1.85, 2.9, .13):
                rivet(B, x, y + s * .056, z, s, bt, .011)
        for a, b in zip(X[:-1], X[1:]):
            x0, x1 = a + .075, b - .075
            for z in (1.79, 2.22, 2.50, 2.58):                     # châssis à guillotine relevé
                B.boite((x0, y - .025, z), (x1, y + .025, z + .035), T.BOIS_TRAM)
            for x in (x0, x1 - .03, (x0 + x1) / 2 - .012):
                B.boite((x, y - .022, 2.225), (x + .025, y + .022, 2.55), T.BOIS_TRAM)
            V.faces([(x0, y, 2.23), (x1, y, 2.23), (x1, y, 2.55), (x0, y, 2.55)], [(0, 1, 2, 3)], [((0, 0), (1, 0), (1, 1), (0, 1))], T.VITRE_D)
            V.faces([(x0, y, 2.62), (x1, y, 2.62), (x1, y, 2.9), (x0, y, 2.9)], [(0, 1, 2, 3)], [((0, 0), (1, 0), (1, 1), (0, 1))], T.VITRE_AMBRE)
            c = (x0 + x1) / 2
            B.tube([(c + (x1 - x0) / 2 * math.cos(t), y + s * .02, 2.66 + .24 * math.sin(t)) for t in np.linspace(0, math.pi, 13)], .02, T.BOIS_TRAM, 6)
            for dx in (-.09, 0, .09):
                B.poutre((c + dx, y, 2.62), (c + dx * 1.9, y, 2.84), .014, .014, T.BOIS_TRAM)
            B.tube([(x0, y + s * .05, 1.98), (x1, y + s * .05, 1.98)], .011, T.LAITON, 6)          # barre d'appui
        # frise crème au nom de la ligne
        B.boite((-XS - .05, y - .065, 2.95), (XS + .05, y + .065, 3.30), T.TRAM_CREME)
        B.boite((-XS - .08, y - .085, 3.27), (XS + .08, y + .085, 3.32), T.BOIS_TRAM)
        B.boite((-XS - .05, y - .075, 2.95), (XS + .05, y + .075, 2.99), T.TRAM_ROUGE)
        T.texte(B, "AVENUE  DES  CHÊNES", (0, y + s * .068, 3.135), (0, s, 0), .2, T.TRAM_VERT)
        T.texte(B, "953", (3.7, y + s * .012, 1.32), (0, s, 0), .26, T.LAITON)
        T.texte(B, "953", (-3.7, y + s * .012, 1.32), (0, s, 0), .26, T.LAITON)
    # cloisons de bout de salle, porte centrale ouverte
    for s in (-1, 1):
        x = s * XS
        for y0, y1 in ((-W / 2, -.42), (.42, W / 2)):
            B.boite((x - .05, y0, .86), (x + .05, y1, 1.75), bt)
            B.boite((x - .045, y0, 1.75), (x + .045, y0 + .09, 2.95), T.BOIS_TRAM), B.boite((x - .045, y1 - .09, 1.75), (x + .045, y1, 2.95), T.BOIS_TRAM)
            B.boite((x - .045, y0, 2.55), (x + .045, y1, 2.6), T.BOIS_TRAM)
            V.faces([(x, y0 + .09, 1.78), (x, y1 - .09, 1.78), (x, y1 - .09, 2.9), (x, y0 + .09, 2.9)], [(0, 1, 2, 3)], [((0, 0), (1, 0), (1, 1), (0, 1))], T.VITRE_D)
        for y in (-.45, .45):
            B.boite((x - .07, y - .04, PL), (x + .07, y + .04, 2.95), T.BOIS_TRAM)
        B.boite((x - .07, -W / 2, 2.95), (x + .07, W / 2, 3.3), T.TRAM_CREME)
    # plates-formes : plancher, pare-neige arrondi, montants, marchepieds, poignées
    for s in (-1, 1):
        prof = [(XS + .05, W / 2), (PORTE[1], W / 2), (6.78, 1.02), (6.98, .55), (XB, 0.)]
        pts = [(s * x, y) for x, y in prof] + [(s * x, -y) for x, y in prof[::-1][1:]]
        for z, mat in ((PL, T.CHENE_V), (.80, T.TRAM_ROUGE)):
            P = [(x, y, z) for x, y in pts]
            T.pan(B, P if s > 0 else P[::-1], mat), T.pan(B, P[::-1] if s > 0 else P, mat)
        bout = [(s * x, y) for x, y in prof[1:]] + [(s * x, -y) for x, y in prof[::-1][1:]]
        for (ax, ay), (bx, by) in zip(bout, bout[1:]):
            for z0, z1, mat in ((.66, .92, T.TRAM_ROUGE), (.92, 1.78, bt), (2.95, 3.30, T.TRAM_CREME)):
                q = [(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)]
                T.pan(B, q, mat), T.pan(B, q[::-1], mat)
            for z in (1.775, 2.9):
                B.poutre((ax, ay, z), (bx, by, z), .09, .07, T.BOIS_TRAM)
            B.poutre((ax, ay, 1.0), (bx, by, 1.0), .012, .03, T.TRAM_CREME), B.poutre((ax, ay, 1.66), (bx, by, 1.66), .012, .03, T.TRAM_CREME)
            B.tube([(ax, ay, 1.78), (ax, ay, 2.95)], .032, T.BOIS_TRAM, 8)
            for k in range(1, 6):
                t = k / 6
                x, y = ax + (bx - ax) * t, ay + (by - ay) * t
                for z in (.96, 1.72):
                    B.tube([(x, y, z), (x + s * .014, y, z)], .012, T.LAITON, 6)
        for y in (-.55, .55):                                      # vitres frontales
            V.faces([(s * 6.96, y - .5, 1.9), (s * 6.96, y + .5, 1.9), (s * 6.96, y + .5, 2.85), (s * 6.96, y - .5, 2.85)], [(0, 1, 2, 3)], [((0, 0), (1, 0), (1, 1), (0, 1))], T.VITRE_D)
        # phare, feu arrière, girouette, pare-buffle, attelage
        B.tube([(s * 7.02, 0, 1.45), (s * 7.19, 0, 1.45)], .17, T.LAITON, 24)
        B.tube([(s * 7.19, 0, 1.45), (s * 7.2, 0, 1.45)], .135, T.PHARE, 24)
        B.tube([(s * 7.2, .155 * math.cos(a), 1.45 + .155 * math.sin(a)) for a in np.linspace(0, math.tau, 25)], .014, T.LAITON, 6)
        for y in (-.8, .8):
            B.tube([(s * 6.86, y, 1.2), (s * 6.93, y, 1.2)], .05, T.FEU_ROUGE, 12)
        B.boite((s * 7.0 - .06, -.62, 2.98), (s * 7.0 + .06, .62, 3.28), T.NOIR_MAT)
        T.texte(B, "12  GARDEN", (s * 7.07, 0, 3.13), (s, 0, 0), .17, T.EMAIL_BLANC)
        for k in range(-7, 8):
            y = k * .14
            x = 6.95 - .35 * (y / 1.1) ** 2
            B.tube([(s * x, y, .62), (s * (x + .22), y, .2)], .016, T.NOIR_MAT, 5)
        for z, d in ((.62, 0.), (.2, .22)):
            B.tube([(s * (6.95 - .35 * (k * .14 / 1.1) ** 2 + d), k * .14, z) for k in range(-7, 8)], .022, T.NOIR_MAT, 6)
        B.boite((s * 7.05 - .14, -.09, .66), (s * 7.05 + .14, .09, .76), T.NOIR_MAT)
        for sy in (-1, 1):
            y = sy * W / 2
            x0, x1 = sorted((s * PORTE[0], s * PORTE[1]))
            for k, (z, d) in enumerate(((.60, .14), (.30, .30))):  # deux marches rabattues
                B.boite((x0, min(sy * (W / 2 - .05), sy * (W / 2 + d)), z - .04), (x1, max(sy * (W / 2 - .05), sy * (W / 2 + d)), z), T.CHENE_V)
                B.boite((x0, sy * (W / 2 + d) - .02, z - .045), (x1, sy * (W / 2 + d) + .02, z + .005), T.LAITON)
            for x in (x0, x1):
                B.poutre((x, sy * (W / 2 - .05), .86), (x, sy * (W / 2 + .3), .28), .04, .06, T.NOIR_MAT)
            for x in (s * (PORTE[0] - .03), s * (PORTE[1] + .03)):
                B.tube([(x, y + sy * .02, 1.05), (x, y + sy * .07, 1.2), (x, y + sy * .07, 2.2), (x, y + sy * .02, 2.35)], .018, T.LAITON, 8)
            B.tube([(s * PORTE[1], y, PL), (s * PORTE[1], y, 2.95)], .04, T.BOIS_TRAM, 8)
            B.boite((x0 - .06, y - .05, 2.95), (x1 + .06, y + .05, 3.3), T.TRAM_CREME)
        # plafond de plate-forme et casquette arrondie
        P = [(x, y, 3.3) for x, y in pts]
        T.pan(B, P, T.TRAM_CREME), T.pan(B, P[::-1], T.TRAM_CREME)
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            T.pan(B, [(ax, ay, 3.3), (bx, by, 3.3), (s * XS, by * .5, 3.56), (s * XS, ay * .5, 3.56)], T.TRAM_ROUGE)
            T.pan(B, [(s * XS, ay * .5, 3.56), (s * XS, by * .5, 3.56), (bx, by, 3.3), (ax, ay, 3.3)], T.TRAM_ROUGE)
        # poste du conducteur : manipulateur et volant de frein
        B.boite((s * 6.55 - .14, .2, PL), (s * 6.55 + .14, .52, 1.9), T.NOIR_MAT)
        B.tourne(s * 6.55, .36, [(1.9, .15), (1.96, .12), (1.98, .02)], T.LAITON, 16)
        B.tube([(s * 6.55, .36, 1.98), (s * 6.55, .36, 2.06), (s * 6.4, .28, 2.08)], .016, T.LAITON, 8)
        B.tube([(s * 6.6, -.45, PL), (s * 6.6, -.45, 1.85)], .025, T.NOIR_MAT, 8)
        B.tube([(s * 6.6 + .19 * math.cos(a), -.45 + .19 * math.sin(a), 1.86) for a in np.linspace(0, math.tau, 25)], .018, T.LAITON, 8)
        for k in range(3):
            a = k * math.pi / 3
            B.tube([(s * 6.6 - .19 * math.cos(a), -.45 - .19 * math.sin(a), 1.86), (s * 6.6 + .19 * math.cos(a), -.45 + .19 * math.sin(a), 1.86)], .01, T.LAITON, 5)
        B.tube([(s * 6.0, -.3, 3.28), (s * 6.0, -.3, 3.1)], .006, T.LAITON, 4)
        B.tourne(s * 6.0, -.3, [(2.94, .12), (3.02, .09), (3.08, .045), (3.11, .01)], T.LAITON, 16)        # la cloche
    # toit bombé à lanterneau
    a = np.linspace(-math.pi / 2, math.pi / 2, 13)
    for q0, q1 in zip(a[:-1], a[1:]):
        P = lambda t, x: (x, (W / 2 + .14) * math.sin(t), 3.30 + .30 * math.cos(t) ** .8 if math.cos(t) > 1e-3 else 3.30)
        T.pan(B, [P(q0, -XS - .08), P(q1, -XS - .08), P(q1, XS + .08), P(q0, XS + .08)], T.TRAM_ROUGE)
    B.boite((-4.8, -.55, 3.55), (4.8, .55, 3.62), T.TRAM_CREME)
    for x in np.arange(-4.75, 4.6, .59):
        for s in (-1, 1):
            B.boite((x - .02, s * .55 - .03, 3.6), (x + .05, s * .55 + .03, 3.86), T.BOIS_TRAM)
            V.faces([(x + .05, s * .555, 3.64), (x + .57, s * .555, 3.64), (x + .57, s * .555, 3.83), (x + .05, s * .555, 3.83)], [(0, 1, 2, 3)], [((0, 0), (1, 0), (1, 1), (0, 1))], T.VITRE_AMBRE)
    B.boite((-4.95, -.68, 3.86), (4.95, .68, 3.92), T.TRAM_ROUGE)
    B.boite((-4.6, -.5, 3.92), (4.6, .5, 3.98), T.TRAM_ROUGE)
    for x in (-3.2, 3.2):
        B.boite((x - .35, -.3, 3.98), (x + .35, .3, 4.06), T.NOIR_MAT)


def interieur(T, B):
    # plancher à lattes
    for y in np.arange(-W / 2 + .14, W / 2 - .12, .11):
        B.boite((-XS + .06, y, PL), (XS - .06, y + .075, PL + .006), T.BOIS_TRAM)
    # plafond cintré crème et nervures vernies
    a = np.linspace(-1.05, 1.05, 9)
    for q0, q1 in zip(a[:-1], a[1:]):
        P = lambda t, x: (x, (W / 2 - .08) * math.sin(t) / math.sin(1.05), 3.22 + .30 * (math.cos(t) - math.cos(1.05)) / (1 - math.cos(1.05)))
        if abs(q0 + q1) / 2 > .36:
            T.pan(B, [P(q0, -XS), P(q0, XS), P(q1, XS), P(q1, -XS)], T.PLAFOND_TRAM)
            T.pan(B, [P(q1, -XS), P(q1, XS), P(q0, XS), P(q0, -XS)], T.PLAFOND_TRAM)
    for x in np.linspace(-XS + .06, XS - .06, 13):
        for s in (-1, 1):
            B.tube([(x, s * (W / 2 - .09), 2.95), (x, s * 1.0, 3.3), (x, s * .56, 3.52)], .022, T.BOIS_TRAM, 6)
    # banquettes réversibles : assise et dossier à lattes, poignée de laiton, piètement de fonte
    for i, x in enumerate(np.arange(-4.55, 4.7, 1.01)):
        for s in (-1, 1):
            y0, y1 = sorted((s * .40, s * 1.19))
            for k in range(5):
                B.boite((x - .24 + k * .096, y0, 1.345), (x - .165 + k * .096, y1, 1.385), T.BOIS_TRAM)
            B.boite((x - .24, y0 + .02, 1.30), (x + .23, y1 - .02, 1.345), T.CANNAGE)
            for y in (y0 + .06, y1 - .06):
                B.poutre((x, y, PL), (x, y, 1.3), .05, .05, T.NOIR_MAT)
                B.tube([(x - .2, y, PL + .02), (x - .1, y, 1.1), (x, y, 1.2), (x + .1, y, 1.1), (x + .2, y, PL + .02)], .018, T.NOIR_MAT, 6)
                B.poutre((x + .06, y, 1.28), (x + .2, y, 1.98), .03, .04, T.BOIS_TRAM)
            for k, z in enumerate((1.62, 1.73, 1.84)):
                xx = x + .075 + (z - 1.28) * .2
                B.boite((xx, y0 + .05, z), (xx + .03, y1 - .05, z + .085), T.BOIS_TRAM)
            B.tube([(x + .23, y0 + .05, 1.98), (x + .23, y0 + .05, 2.07), (x + .23, y1 - .05, 2.07), (x + .23, y1 - .05, 1.98)] if s > 0 else [(x + .23, y0 + .05, 1.98), (x + .23, y0 + .05, 2.07), (x + .23, y1 - .05, 2.07), (x + .23, y1 - .05, 1.98)], .018, T.LAITON, 8)
            SIEGES.append([float(x - .02), float(s * .8), 1.38])
    # mains courantes, poignées, lampes, cordon de cloche
    for s in (-1, 1):
        B.tube([(-XS + .1, s * .42, 2.78), (XS - .1, s * .42, 2.78)], .016, T.LAITON, 8)
        for x in np.arange(-5.0, 5.1, 1.01):
            B.tube([(x + .5, s * .42, 2.78), (x + .5, s * .42, 3.4)], .009, T.LAITON, 5)
        for x in np.arange(-4.8, 4.9, .5):
            B.tube([(x, s * .42, 2.77), (x, s * .42, 2.66)], .007, T.CUIR, 4)
            B.tube([(x + .055 * math.cos(a), s * .42, 2.60 + .06 * math.sin(a)) for a in np.linspace(0, math.tau, 13)], .009, T.LAITON, 5)
    for x in np.linspace(-4.4, 4.4, 6):
        B.tourne(x, 0, [(3.36, .03), (3.40, .075), (3.46, .045), (3.53, .02)], T.LUMIERE, 14)
        B.tourne(x, 0, [(3.46, .09), (3.54, .1), (3.58, .02)], T.LAITON, 14)
    B.tube([(-6.0, -.3, 3.1), (-XS, -.3, 3.08), (XS, -.3, 3.08), (6.0, -.3, 3.1)], .007, T.VELOURS, 4)
    # réclames peintes sous le plafond
    for s in (-1, 1):
        for i, x in enumerate(np.linspace(-3.8, 3.8, 4)):
            txt = ("CAFÉ  DU  COIN", "PRALINES  MARIE", "HÔTEL  MAGNOLIA", "GLACES  BAYOU")[(i + (s > 0) * 2) % 4]
            B.boite((x - .75, s * 1.235 - .012, 2.99), (x + .75, s * 1.235 + .012, 3.19), T.EMAIL_BLANC)
            T.texte(B, txt, (x, s * 1.218, 3.09), (0, -s, 0), .095, T.EMAIL_BLEU)


def perche(T, B):
    """Perche à trolley : le pied à l'origine (sur le toit), montant vers +x jusqu'au fil."""
    B.tourne(0, 0, [(0, .2), (.06, .16), (.16, .07), (.22, .1)], T.NOIR_MAT, 16)
    B.tube([(0, 0, .2), (4.2, 0, 5.47 - 4.06)], [.034, .02], T.NOIR_MAT, 8)
    for y in (-.07, .07):
        B.tube([(.05, y, .2), (.85, y * .3, .43)], .012, T.ACIER, 6)
    B.tube([(4.16, 0, 1.40), (4.26, 0, 1.45)], .028, T.LAITON, 8)
    B.tube([(4.22, -.03, 1.455), (4.22, .03, 1.455)], .055, T.LAITON, 14)
    B.tube([(4.2, 0, 1.38), (2.6, 0, .25), (1.9, 0, -.05)], .005, T.CUIR, 3)


def collisions(T):
    L = []
    c = T.coll
    c((-XS, -W / 2 + .05, .66), (XS, W / 2 - .05, PL), L)
    for s in (-1, 1):
        c((-XS, s * W / 2 - .07, PL), (XS, s * W / 2 + .07, 1.8), L)
        for y0, y1 in ((-W / 2, -.45), (.45, W / 2)):
            c((s * XS - .06, y0, PL), (s * XS + .06, y1, 2.95), L)
        a, b = sorted((s * (XS + .02), s * 6.6))
        c((a, -W / 2, .66), (b, W / 2, PL), L)
        a, b = sorted((s * 6.6, s * XB))
        c((a, -1.0, PL), (b, 1.0, 1.9), L)
        for sy in (-1, 1):
            c((min(s * PORTE[1], s * 6.8), sy * 1.2 - .08, PL), (max(s * PORTE[1], s * 6.8), sy * 1.2 + .08, 1.9), L)
            x0, x1 = sorted((s * PORTE[0], s * PORTE[1]))
            for z, d in ((.60, .14), (.30, .30)):
                c((x0, min(sy * (W / 2 - .05), sy * (W / 2 + d)), z - .08), (x1, max(sy * (W / 2 - .05), sy * (W / 2 + d)), z), L)
        for x in np.arange(-4.55, 4.7, 1.01):
            c((x - .2, min(s * .46, s * 1.19), PL), (x + .2, max(s * .46, s * 1.19), 1.38), L)
    c((-XS, -W / 2, 3.6), (XS, W / 2, 3.7), L)
    return L


def tramway(T):
    del BOITES[:], SIEGES[:]
    T.BOIS_TRAM = T.uni("gd_tram_bois", (.16, .065, .028), .3)
    T.VITRE_AMBRE = T.uni("gd_vitre_ambre", (.55, .26, .05), .12, .2, .25)
    T.PLAFOND_TRAM = T.uni("gd_tram_plafond", (.66, .63, .52), .5, 0., .05)
    B, V, I, P = T.Bois(), T.Bois(), T.Bois(), T.Bois()
    caisse(T, B, V)
    interieur(T, I)
    perche(T, P)
    T.ecrit("gd_tram", B), T.ecrit("gd_tram_int", I), T.ecrit("gd_tram_vitres__verre", V), T.ecrit("gd_tram_perche", P)
    BOITES.extend(collisions(T))
