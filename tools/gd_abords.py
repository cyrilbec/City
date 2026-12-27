"""Rues, jardins, mobilier, chênes taillés au gabarit du tramway et description du quartier (copies, portes, collisions, lampes, vie), appelé par gd_export.py.
Coordonnées locales au quartier (mètres, x est, y nord) ; voir out/bayou/ue/gd_plan.json."""
import math
import random

import bmesh
import bpy
import numpy as np

from commun import donnees

# avenue : trottoir, chaussée, terre-plein (deux voies au milieu, chênes sur les bords), chaussée, trottoir
TN, CN, TP, CS, TS = (-3.6, -.1), (-6.1, -3.6), (-18.6, -6.1), (-21.1, -18.6), (-24.6, -21.1)
VOIES = (-10.6, -14.1)
RANGS = ((-6.6, -math.pi / 2), (-18.1, math.pi / 2))      # rangs de chênes : y, direction des voies vue du tronc
GABARIT = dict(demi=1.55, haut=6.2)                       # volume libre au-dessus de chaque voie (voiture 2,6 m + marge ; toit et perche)
X_TRAM = 192.0
TRANS = ((-124., -112.), (-58., -46.), (46., 58.), (112., 124.))       # rues transversales (x), agrandissement compris
XB = 215.0                                                            # bout des trottoirs et de l'avenue
ARRETS = (-172., -132., -70., -24., 22., 70., 132., 172.)
EMPRISE = tuple(donnees.places()["garden"]["emprise"])                # la place du quartier dans L_Monde (fiche de la zone 13)
HORIZON = (-330., -200., 330., 200.)                                  # la dalle d'herbe de sa carte à part
def dans_rue(x, marge=0.):
    return any(a - marge < x < b + marge for a, b in TRANS)
COPIES, BOITES, LAMPES, PORTES, MAISONS_Q = {}, [], [], [], []
VIE = dict(marcheurs=[], gens=[], berceuses=[], chats=[], pigeons=[], ecureuils=[], vehicules=[], sons=[], oiseaux=[])


def met(n, x, y, z=0., a=0., e=1.):
    COPIES.setdefault(n, []).append([round(float(x), 3), round(float(y), 3), round(float(z), 3), round(float(a), 4), round(float(e), 3)])


def pose_boites(L, ox, oy, a=0.):
    """Boîtes d'un repère local, posées en (ox, oy) et tournées de a."""
    c, s = math.cos(a), math.sin(a)
    for q in L:
        r = list(q[:8]) + [0.] * (8 - len(q[:8]))
        r[0], r[1] = ox + c * q[0] - s * q[1], oy + s * q[0] + c * q[1]
        r[6] = q[6] + a
        BOITES.append([round(float(v), 4) for v in r])


def boite(T, a, b):
    T.coll(a, b, BOITES)


# ------------------------------------------------------------------ petites choses
def chapelet(T, B, a, b, fleche, mat, pas=.034):
    """Collier de Mardi Gras pendu de a à b, en perles."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    n = max(4, int((np.linalg.norm(b - a) + 2 * fleche) / pas))
    for k in range(n + 1):
        t = k / n
        p = a + (b - a) * t - np.array((0, 0, fleche * 4 * t * (1 - t)))
        r = .016
        V = [p + d for d in (np.array((r, 0, 0)), np.array((0, r, 0)), np.array((-r, 0, 0)), np.array((0, -r, 0)), np.array((0, 0, r)), np.array((0, 0, -r)))]
        F = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)]
        B.faces(V, F, [[(0, 0), (1, 0), (.5, 1)]] * 8, mat)


def borne_cheval(T, B, x, y):
    """Borne à chevaux de fonte : fût cannelé, tête de cheval stylisée et anneau."""
    B.tourne(x, y, [(0, .11), (.08, .09), (.2, .055), (.9, .045), (.95, .065), (1.0, .05)], T.NOIR_MAT, 12)
    B.tube([(x, y, .98), (x, y - .02, 1.12), (x, y - .09, 1.2), (x, y - .19, 1.13)], [.055, .05, .048, .026], T.NOIR_MAT, 10)
    for s in (-1, 1):
        B.tube([(x + s * .03, y - .045, 1.22), (x + s * .045, y - .03, 1.3)], [.018, .002], T.NOIR_MAT, 6)
    B.tube([(x + .06 * math.cos(a), y - .235, 1.06 + .06 * math.sin(a)) for a in np.linspace(0, math.tau, 17)], .009, T.NOIR_MAT, 6)
    boite(T, (x - .1, y - .1, 0), (x + .1, y + .1, 1.0))


def plaque(T, B, x, y, noms):
    """Poteau de rue à deux plaques émaillées croisées."""
    B.tourne(x, y, [(0, .1), (.3, .045), (2.75, .035), (2.82, .06), (2.9, .005)], T.FER_VERT, 10)
    for k, (nom, n) in enumerate(zip(noms, ((0, 1, 0), (1, 0, 0)))):
        z = 2.5 - .22 * k
        L = .075 * len(nom) * .62 + .1
        a, b = ((x - L, y - .012, z - .085), (x + L, y + .012, z + .085)) if n[1] else ((x - .012, y - L, z - .085), (x + .012, y + L, z + .085))
        B.boite(a, b, T.EMAIL_BLEU)
        for s in (-1, 1):
            T.texte(B, nom, (x + s * n[0] * .014, y + s * n[1] * .014, z), (s * n[0], s * n[1], 0), .11, T.EMAIL_BLANC)
    boite(T, (x - .08, y - .08, 0), (x + .08, y + .08, 2.0))


def bananier_azalees(T, B, g, x, y, mats):
    for _ in range(3):
        T.feuillage(B, g, (x + g.uniform(-.4, .4), y + g.uniform(-.3, .3), .28), (.36, .34, .28), 150, [T.BUIS], (.035, .06))
    T.feuillage(B, g, (x, y - .05, .45), (.55, .42, .2), 210, [g.choice(mats)], (.03, .055))
    T.feuillage(B, g, (x, y - .05, .28), (.6, .46, .16), 70, [T.BUIS], (.05, .09))


def camelia(T, B, g, x, y):
    T.feuillage(B, g, (x, y, .9), (.55, .55, .8), 700, [T.BUIS, T.MAGNOLIA], (.05, .085))
    T.feuillage(B, g, (x, y, .95), (.6, .6, .8), 55, [T.FL_ROUGE], (.07, .11))


def magnolia(T, B, g, x, y):
    B.tube([(x, y, 0), (x + .05, y, 1.4), (x, y + .05, 2.8), (x, y, 4.2)], [.17, .12, .08, .03], T.RACINE_M, 10)
    for k in range(9):
        a, z = k * 2.4, 1.7 + k * .28
        r = 1.35 * (1 - (k / 11) ** 2)
        c = (x + r * math.cos(a) * .7, y + r * math.sin(a) * .7, z + .35)
        B.tube([(x, y, z - .2), c], [.05, .012], T.RACINE_M, 6)
        T.feuillage(B, g, c, (.75, .75, .45), 230, [T.MAGNOLIA], (.13, .22))
        for _ in range(3):
            f = (c[0] + g.uniform(-.55, .55), c[1] + g.uniform(-.55, .55), c[2] + g.uniform(.1, .4))
            T.feuillage(B, g, f, (.07, .07, .04), 9, [T.FL_BLANC], (.08, .12))
    boite(T, (x - .18, y - .18, 0), (x + .18, y + .18, 3.))


def fontaine(T, B, g, x, y):
    """Vasque de pierre à deux étages, eau sombre et jets en filets."""
    for k in range(16):
        a, b = k * math.tau / 16, (k + 1) * math.tau / 16
        B.poutre((x + 1.1 * math.cos(a), y + 1.1 * math.sin(a), .22), (x + 1.1 * math.cos(b), y + 1.1 * math.sin(b), .22), .18, .44, T.PIERRE)
        T.pan(B, [(x, y, .36), (x + 1.05 * math.cos(a), y + 1.05 * math.sin(a), .36), (x + 1.05 * math.cos(b), y + 1.05 * math.sin(b), .36)], T.EAU_V)
    B.tourne(x, y, [(0, .28), (.3, .16), (.75, .1), (.95, .14), (1.0, .46), (1.08, .5), (1.1, .42)], T.PIERRE, 20)
    T.pan(B, [(x + .44 * math.cos(a), y + .44 * math.sin(a), 1.085) for a in np.linspace(0, math.tau, 17)[:-1]], T.EAU_V)
    B.tourne(x, y, [(1.05, .1), (1.4, .05), (1.55, .08), (1.6, .2), (1.64, .16), (1.7, .04), (1.82, .06), (1.9, .005)], T.PIERRE, 16)
    for k in range(10):
        a = k * math.tau / 10
        B.tube([(x + r * math.cos(a), y + r * math.sin(a), z) for r, z in ((.4, 1.09), (.55, 1.14), (.68, .95), (.76, .65), (.8, .37))], .006, T.JET, 4)
    boite(T, (x - 1.15, y - 1.15, 0), (x + 1.15, y + 1.15, .55))


def ecureuil(T):
    """Écureuil gris, museau vers +x, posé sur ses pattes à l'origine."""
    B = T.Bois()
    B.tube([(-.07, 0, .06), (-.03, 0, .085), (.04, 0, .085), (.08, 0, .075)], [.035, .052, .042, .028], T.POIL, 10)
    B.tube([(.08, 0, .085), (.105, 0, .12), (.14, 0, .12), (.168, 0, .11)], [.028, .036, .027, .006], T.POIL, 10)
    B.tube([(-.07, 0, .075), (-.13, 0, .09), (-.16, 0, .15), (-.14, 0, .23), (-.09, 0, .25)], [.022, .048, .062, .052, .014], T.POIL, 12)
    B.tube([(-.02, 0, .055), (.05, 0, .06)], [.035, .026], T.VENTRE, 8)
    for s in (-1, 1):
        B.tube([(.115, s * .024, .145), (.11, s * .034, .185)], [.014, .002], T.POIL, 6)
        B.tube([(.15, s * .022, .128), (.153, s * .028, .129)], .006, T.NOIR_MAT, 6)
        B.tube([(-.05, s * .04, .06), (-.02, s * .045, .012), (.02, s * .045, .008)], [.022, .012, .008], T.POIL, 6)
        B.tube([(.06, s * .028, .06), (.085, s * .028, .008), (.11, s * .028, .006)], [.014, .008, .006], T.POIL, 6)
    T.ecrit("gd_ecureuil", B, True)


# ------------------------------------------------------------------ une parcelle : grille, portail, allée, jardin
def jardin(T, nom, L, P, porte_x, seed, style, haute=1.35):
    """Parcelle de L m de large et P m de profondeur devant la maison : grille en bordure du trottoir (y = 0), pelouse, allée, massifs."""
    g, B = random.Random(seed), T.Bois()
    K = []
    T.monde(B, (-L / 2, 0, -.2), (L / 2, P + 16, .02), T.HERBE)
    T.monde(B, (porte_x - .8, -.05, 0), (porte_x + .8, P - 1.8, .03), T.PAVE)
    for s in (-1, 1):
        T.monde(B, (porte_x + s * .8 - .07, 0, .02), (porte_x + s * .8 + .07, P - 1.9, .11), T.BRIQUE)
    for a, b in ((-L / 2, porte_x - .9), (porte_x + .9, L / 2)):
        T.monde(B, (a, -.12, 0), (b, .12, .28), T.PIERRE)
        for zz, e in ((.40, .028), (.50, .016), (haute - .12, .032)):
            B.poutre((a, 0, zz), (b, 0, zz), .032, e, T.FER)
        for x in np.arange(a + .06, b, .115):
            B.tube([(x, 0, .28), (x, 0, haute)], .0085, T.FER, 5)
            B.tourne(x, 0, [(haute, .011), (haute + .04, .027), (haute + .14, .002)], T.FER, 6)
            B.tourne(x, 0, [(.41, .016), (.45, .006), (.50, .016)], T.FER, 6)
        for x in np.arange(a + .12, b - .1, .46):
            T.anneau(B, (x, 0, haute - .28), .09, T.FER, .006, 12)
            T.anneau(B, (x + .23, 0, haute - .42), .055, T.FER, .005, 10)
        T.haie(B, g, a + .15, b - .15, .55, .72, .55)
        T.coll((a, -.12, 0), (b, .12, haute + .1), K)
    for x in (porte_x - .95, porte_x + .95, -L / 2 + .06, L / 2 - .06):
        B.tourne(x, 0, [(0, .09), (.3, .062), (haute + .15, .052), (haute + .2, .085), (haute + .3, .03), (haute + .36, .065), (haute + .46, .002)], T.FER, 10)
        T.coll((x - .07, -.07, 0), (x + .07, .07, haute + .2), K)
    for s in (-1, 1):                                      # portail grand ouvert, vantaux rabattus vers le jardin
        ang = math.radians(84)
        p0 = np.array((porte_x + s * .93, 0., 0.))
        d = np.array((-s * math.cos(ang), math.sin(ang), 0.))
        for k in range(7):
            p = p0 + d * (.06 + k * .115)
            top = haute - .05 + .2 * math.sin(math.pi * (k + .5) / 14)
            B.tube([p + (0, 0, .1), p + (0, 0, top)], .0085, T.FER, 5)
            B.tourne(float(p[0]), float(p[1]), [(top, .011), (top + .03, .022), (top + .1, .002)], T.FER, 6)
        for zz in (.16, haute - .25):
            B.poutre(p0 + (0, 0, zz), p0 + d * .82 + (0, 0, zz), .03, .035, T.FER)
        T.coll((porte_x + s * .96 - .05, 0, 0), (porte_x + s * .96 + .05, .85, haute), K)
    for x in (-L / 2 + .04, L / 2 - .04):                  # haies mitoyennes
        for y in np.arange(.5, P - .5, .5):
            T.feuillage(B, g, (x, y, .55), (.25, .32, .55), 190, [T.BUIS], (.035, .065))
        T.coll((x - .25, 0, 0), (x + .25, P - .3, 1.1), K)
    FL = [T.FL_ROSE, T.FL_BLANC, T.FL_ROUGE, T.FL_MAUVE]
    for s in (-1, 1):                                      # buis, azalées et couvre-sol le long de l'allée
        for i, y in enumerate(np.arange(1.3, P - 2.4, 1.15)):
            x = porte_x + s * 1.3
            T.feuillage(B, g, (x, y, .22), (.30, .30, .24), 220, [T.BUIS], (.03, .055))
            T.feuillage(B, g, (x + s * .55, y + .4, .14), (.34, .34, .12), 110, [T.GAZON], (.08, .17))
            T.feuillage(B, g, (x + s * .55, y + .4, .28), (.30, .30, .08), 80, [FL[(i + seed) % 4]], (.03, .055))
    for x in np.arange(-L / 2 + 1.0, L / 2 - .9, 1.35):    # massifs au pied de la galerie
        if abs(x - porte_x) > 2.0:
            bananier_azalees(T, B, g, x, P - 2.3, [FL[seed % 4], FL[(seed + 2) % 4]])
    T.monde(B, (-L / 2 + .4, 1.0, .01), (-L / 2 + .5, P - 2.9, .1), T.BRIQUE)
    camelia(T, B, g, -L / 2 + 1.2, P - 4.4), camelia(T, B, g, L / 2 - 1.1, 2.0)
    if style in ("colonnes", "fonte"):
        fontaine(T, B, g, porte_x + (L * .27 if porte_x <= 0 else -L * .27), P * .42)
        magnolia(T, B, g, -L / 2 + 2.2 if porte_x >= -.5 else L / 2 - 2.2, P * .45)
    else:
        magnolia(T, B, g, L / 2 - 2.4, P * .45)
    for x in (-L / 2 + 1.0, L / 2 - 1.0):                  # crêpes myrtes aux angles
        y = 1.3
        if x > 0 and style in ("colonnes", "fonte"):
            y = P - 1.4
        for k in range(4):
            a = k * 1.6
            B.tube([(x, y, 0), (x + .22 * math.cos(a), y + .22 * math.sin(a), 1.2), (x + .5 * math.cos(a), y + .45 * math.sin(a), 2.3)], [.055, .04, .018], T.RACINE_M, 6)
        for k in range(7):
            c = (x + g.uniform(-.7, .7), y + g.uniform(-.55, .55), 2.3 + g.uniform(-.4, .8))
            T.feuillage(B, g, c, (.55, .5, .4), 190, [T.BUIS], (.05, .085)), T.feuillage(B, g, (c[0], c[1], c[2] + .28), (.42, .38, .24), 110, [T.FL_ROSE if x > 0 else T.FL_BLANC], (.045, .08))
    for x in np.arange(-L / 2 + 1.5, L / 2 - 1.4, 2.6):    # colliers oubliés sur la grille
        if abs(x - porte_x) > 1.6 and g.random() < .6:
            chapelet(T, B, (x, -.035, haute + .02), (x + g.uniform(.2, .4), -.035, haute + .02), g.uniform(.2, .45), g.choice((T.PERLE_V, T.PERLE_O, T.PERLE_M)))
    T.ecrit(nom, B)
    return K


# ------------------------------------------------------------------ rues et terrain
def rues(T):
    g, B = random.Random(5), T.Bois()
    monde, X0, X1 = T.monde, -XB, XB
    BANDES = ((-90., -64., "bloc"), (-64., -52., "rue"), (-52., -24.6, "bloc"), (-24.6, -.1, "avenue"), (-.1, 30., "bloc"), (30., 42., "rue"), (42., 90., "bloc"))
    ilots = tuple(zip((X0,) + tuple(b for a, b in TRANS), tuple(a for a, b in TRANS) + (X1,)))

    def trottoir(x0, y0, x1, y1, briques=True):
        monde(B, (x0, y0, -.25), (x1, y1, -.01), T.BETON)
        boite(T, (x0, y0, -1.), (x1, y1, .02))
        if briques:
            monde(B, (x0 + .2, y0 + .2, -.03), (x1 - .2, y1 - .2, .02), T.PAVE)

    def chaussee(x0, y0, x1, y1):
        monde(B, (x0, y0, -.3), (x1, y1, -.14), T.BITUME)
        boite(T, (x0, y0, -1.), (x1, y1, -.14))

    monde(B, (-330, -200, -1.4), (330, 200, -.32), T.HERBE)
    for y0, y1, genre in BANDES:
        if genre == "bloc":
            for x0, x1 in ilots:
                monde(B, (x0, y0, -.3), (x1, y1, -.012), T.HERBE)
                boite(T, (x0, y0, -1.), (x1, y1, .0))
            for x0, x1 in TRANS:
                trottoir(x0, y0, x0 + 2.5, y1), trottoir(x1 - 2.5, y0, x1, y1)
                chaussee(x0 + 2.5, y0, x1 - 2.5, y1)
        elif genre == "rue":
            for x0, x1 in ilots:
                trottoir(x0, y0, x1, y0 + 2.6), trottoir(x0, y1 - 2.6, x1, y1)
                chaussee(x0, y0 + 2.6, x1, y1 - 2.6)
            for x0, x1 in TRANS:
                chaussee(x0, y0, x1, y1)
    # l'avenue
    for x0, x1 in ilots:
        for ya, yb in (TS, TN):
            monde(B, (x0, ya, -.25), (x1, yb, -.01), T.BETON)
            boite(T, (x0, ya, -1.), (x1, yb, .02))
            x = x0
            while x < x1 - .1:                                # briques posées par dalles, soulevées et basculées par les racines
                q = max(0, math.sin(x * .41) * math.sin(x * .13 + 2))
                a, b = max(ya, -24.6) + .12, min(yb, -.1) - .5 if ya > -10 else yb - .12
                if ya > -10:
                    a, b = ya + .12, yb - .5
                else:
                    a, b = ya + .5, yb - .12
                z0, z1, z2 = .016 + .055 * q * g.random(), .016 + .055 * q * g.random(), .016 + .02 * q
                T.pan(B, [(x, a, z0), (min(x1, x + 1.17), a, z1), (min(x1, x + 1.17), b, z2), (x, b, .016)], T.PAVE)
                x += 1.2
            for x in np.arange(x0 + 1, x1 - 1, 2.1):
                T.feuillage(B, g, (x + g.uniform(-.6, .6), ya + .35 if ya > -10 else yb - .35, .04), (.5, .16, .05), 50, [T.GAZON], (.05, .1))
        for ya, yb in (CS, CN):
            chaussee(x0, ya, x1, yb)
        monde(B, (x0, TP[0], -.25), (x1, TP[1], -.02), T.HERBE)
        boite(T, (x0, TP[0], -1.), (x1, TP[1], -.01))
        for y in (CS[0], CS[1], CN[0], CN[1]):
            monde(B, (x0, y - .1, -.25), (x1, y + .1, .012), T.PIERRE)
        for x in np.arange(x0 + .5, x1 - .5, .75):
            for _ in range(3):
                y = g.uniform(TP[0] + .3, TP[1] - .3)
                if min(abs(y - v) for v in VOIES) > 1.0:
                    T.feuillage(B, g, (x + g.uniform(-.4, .4), y, .02), (.3, .3, .05), 22, [T.GAZON], (.04, .09))
    for x0, x1 in TRANS:
        chaussee(x0, TS[0], x1, TN[1])
    for c in VOIES:                                          # traverses dans l'herbe, rails polis, continus aux carrefours
        for x in np.arange(-226, 226, .65):
            if not any(a - .3 < x < b for a, b in TRANS):
                monde(B, (x, c - 1.15, -.05), (x + .22, c + 1.15, .006), T.PLANCHER)
        for s in (-.72, .72):
            monde(B, (-226, c + s - .035, -.14), (226, c + s + .035, .085), T.ACIER)
            monde(B, (-226, c + s - .07, -.14), (226, c + s - .045, .0), T.NOIR_MAT)
    mil = sum(VOIES) / 2
    for x in np.arange(-209, 210, 22):                       # poteaux entre les voies, consoles et fils
        if any(a - 1 < x < b + 1 for a, b in TRANS):
            continue
        B.tourne(x, mil, [(0, .12), (.6, .08), (5.9, .065), (6.1, .09), (6.2, .005)], T.FER_VERT, 10)
        for c in VOIES:
            B.tube([(x, mil, 5.75), (x, c, 5.56)], .022, T.FER_VERT, 5)
            B.tube([(x, mil, 6.05), (x, c, 5.57)], .008, T.FER, 4)
        boite(T, (x - .1, mil - .1, 0), (x + .1, mil + .1, 3.0))
    for c in VOIES:
        B.tube([(-226, c, 5.53), (226, c, 5.53)], .008, T.FER, 4)
    # réverbères à crosse, loin des voies
    for x in (-199.5, -174.5, -149.5, -106., -88., -70., -35., -8., 19., 41., 70., 88., 106., 149.5, 174.5, 199.5):
        for y in (-3.25, -21.4):
            reverbere(T, B, x, y)
    for x in (-199.5, -174.5, -149.5, -126.5, -92., -60.5, -20., 20., 60.5, 92., 126.5, 149.5, 174.5, 199.5):
        reverbere(T, B, x, 32.), reverbere(T, B, x, -62.)
    for x in (-124., 112.):
        plaque(T, B, x - .6, -2.9, ("AVENUE DES CHÊNES", "RUE DES LILAS" if x > 0 else "RUE DES MYRTES"))
    plaque(T, B, 124.6, 32., ("RUE DES TOURTERELLES", "RUE DES LILAS"))
    plaque(T, B, -124.6, 32., ("RUE DES TOURTERELLES", "RUE DES MYRTES"))
    for x in (-58., 58.):
        plaque(T, B, x - math.copysign(.6, x), -2.9, ("AVENUE DES CHÊNES", "RUE PRYTANÉE"))
    plaque(T, B, -44.9, -2.9, ("AVENUE DES CHÊNES", "RUE DU MAGNOLIA"))
    plaque(T, B, 44.9, -2.9, ("AVENUE DES CHÊNES", "RUE DES CAMÉLIAS"))
    plaque(T, B, 44.9, 32., ("RUE DES TOURTERELLES", "RUE DES CAMÉLIAS"))
    for x in ARRETS:                                          # arrêts du tramway
        y = VOIES[0] + 2.25
        B.tourne(x + 6.6, y, [(0, .08), (2.5, .03), (2.55, .045), (2.62, .005)], T.FER_VERT, 10)
        B.boite((x + 6.6 - .22, y - .012, 2.05), (x + 6.6 + .22, y + .012, 2.42), T.EMAIL_BLANC)
        for s in (-1, 1):
            T.texte(B, "ARRÊT", (x + 6.6, y + s * .014, 2.3), (0, s, 0), .1, T.FEU_ROUGE)
            T.texte(B, "TRAMWAY", (x + 6.6, y + s * .014, 2.16), (0, s, 0), .075, T.EMAIL_BLEU)
    for x in (-181., -156., -38.5, -19.5, 2., 24.6, 39., 144., 169.):     # bornes à chevaux au bord du trottoir
        borne_cheval(T, B, x, -3.2)
    for x in [float(v) for v in np.arange(-40, 41, 8.3)] + [-184., -171., -159., -147., -133., 132., 145., 158., 170., 183.]:          # racines qui crèvent l'herbe au pied des chênes
        for y, sens in ((RANGS[0][0], 1), (RANGS[1][0], -1)):
            for k in range(4):
                a = g.uniform(-.7, .7)
                p = [(x + g.uniform(-.5, .5), y, .05)]
                for i in range(1, 6):
                    p.append((p[0][0] + math.sin(a) * i * .32 + g.uniform(-.1, .1), y + sens * min(.95, math.cos(a) * i * .28), .04 * (1 - i / 6) - .02))
                B.tube(p, [.075 * (1 - i / 7) for i in range(6)], T.RACINE_M, 8)
    for x in (-174.5, -149.5, -35., -8., 19., 41., 149.5, 174.5):
        for k, m in enumerate((T.PERLE_V, T.PERLE_O, T.PERLE_M)):
            chapelet(T, B, (x - .12 + k * .05, -3.25, 3.3), (x + .06 + k * .05, -3.25, 3.3), .28 + .07 * k, m)
    # La grande dalle d'herbe est coupée à l'emprise : au-delà, dans L_Monde, c'est le terrain de la carte. Le pourtour part dans
    # gd_herbe_loin, que seule la carte du quartier montre (dans L_Monde, VCGarden doit sauter les copies « _loin »).
    herbe = T.touffes("gd_rue", B, 2.5)                      # tirées sur la dalle entière : le terre-plein garde ses touffes
    D = T.Bois()
    monde(D, (EMPRISE[0], EMPRISE[1], -1.4), (EMPRISE[2], EMPRISE[3], -.32), T.HERBE)
    B.v[:6], B.uv[:24] = D.v, D.uv                           # les six premières faces de B sont cette dalle
    tire, T.touffes = T.touffes, lambda *a: herbe                     # ecrit() reprend ces touffes au lieu d'en tirer sur la dalle coupée
    T.ecrit("gd_rue", B)
    T.touffes = tire
    loin(T)
    bouts(T)


def loin(T):
    """Le pourtour de la dalle d'herbe, de l'emprise à l'horizon de la carte du quartier."""
    B = T.Bois()
    (X0, Y0, X1, Y1), (x0, y0, x1, y1) = HORIZON, EMPRISE
    for a, b in (((X0, Y0), (x0, Y1)), ((x1, Y0), (X1, Y1)), ((x0, Y0), (x1, y0)), ((x0, y1), (x1, Y1))):
        T.monde(B, (*a, -1.4), (*b, -.32), T.HERBE)
    T.ecrit("gd_herbe_loin", B)                              # pas de touffes au loin (ecrit n'en sème que sur gd_rue et les jardins)


def bouts(T):
    """Les deux bouts de l'avenue dans L_Monde : le terrain y est à -0,25, les chaussées, trottoirs et rails s'arrêtaient en marche
    ou en l'air. Pentes douces jusqu'au sol et lit de pavés sous les rails. Posé par unreal/scripts/socle.py (« maillages » de la fiche)."""
    B = T.Bois()
    sol = -.26

    def pan(s, xa, xb, ya, yb, za, zb, mat):
        """Dessus penché de |x| = xa (haut za) à xb (haut zb), et ses flancs jusqu'au sol."""
        a, b = s * xa, s * xb
        V = [(a, ya, za), (b, ya, zb), (b, yb, zb), (a, yb, za)]
        faces = [V, [(a, ya, sol), (b, ya, sol), V[1], V[0]], [V[3], V[2], (b, yb, sol), (a, yb, sol)]]
        for Q in faces:
            if s < 0:
                Q = Q[::-1]
            B.faces(Q, [(0, 1, 2, 3)], [[(q[0], q[1] + q[2]) for q in Q]], mat)

    for s in (-1, 1):
        for ya, yb in (TS, TN):
            pan(s, XB, XB + 5., ya, yb, -.01, sol, T.BETON)
        for ya, yb in (CS, CN):
            pan(s, XB, XB + 3., ya, yb, -.14, sol, T.BITUME)
        pan(s, XB, 227., TP[0], TP[1], -.06, -.06, T.PAVE)
        pan(s, 227., 232., TP[0], TP[1], -.06, sol, T.PAVE)
    T.ecrit("gd_monde_bouts", B)


def limites(T):
    """Murs invisibles du quartier. Renvoie les rangs, dans BOITES, des bouchons en travers de l'avenue : dans L_Monde la route de
    la carte y arrive aux deux bouts, VCGarden doit les sauter (« boites_hors_monde »)."""
    hors = []
    for x in (-202, 201):
        for ya, yb in ((-66, TS[0]), (TS[0], TN[1]), (TN[1], 80)):
            if (ya, yb) == (TS[0], TN[1]):
                hors.append(len(BOITES))
            T.coll((x, ya, 0), (x + 1, yb, 3), BOITES)
    for y in (79, -66):
        T.coll((-202, y, 0), (202, y + 1, 3), BOITES)
    return hors


def reverbere(T, B, x, y):
    B.tourne(x, y, [(0, .16), (.12, .15), (.5, .085), (3.3, .05), (3.45, .085)], T.FER, 12)
    for k in range(4):
        a = k * math.pi / 2
        B.tube([(x, y, 2.95), (x + .14 * math.cos(a), y + .14 * math.sin(a), 3.12), (x + .05 * math.cos(a), y + .05 * math.sin(a), 3.3)], .01, T.FER, 4)
    T.lanterne(B, x, y, 3.62)
    boite(T, (x - .1, y - .1, 0), (x + .1, y + .1, 2.6))
    LAMPES.append(dict(p=[x, y, 3.62], w=28., n="reverbere"))


# ------------------------------------------------------------------ chênes taillés au gabarit
def chene_taille(T, n, sens):
    """Chêne du bayou dont les branches, la mousse et les racines sont repoussées vers le haut du côté des voies (côté local +y si sens = 1, -y sinon) :
    rien ne descend sous la voûte, sans moignon."""
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(T.SORTIE / "fbx" / f"chene{n}.fbx"))
    ob = next(o for o in bpy.data.objects if o not in avant and o.type == "MESH")
    m = ob.matrix_world.copy()
    ob.parent = None
    me = ob.data
    me.transform(m)
    ob.matrix_world.identity()
    V = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", V)
    V = V.reshape(-1, 3)
    lisse = lambda t: np.clip(t, 0, 1) ** 2 * (3 - 2 * np.clip(t, 0, 1))
    V[:, 2] += 4.2 * lisse((V[:, 2] - .8) / 1.5)                                    # le fût s'allonge : toute la couronne monte, rien ne s'étire
    nf = len(me.polygons)
    c = np.empty(nf * 3, np.float32)
    me.polygons.foreach_get("center", c)
    c = c.reshape(-1, 3)
    mi = np.empty(nf, np.int32)
    me.polygons.foreach_get("material_index", mi)
    zc = c[:, 2] + 4.2 * lisse((c[:, 2] - .8) / 1.5)
    souple = np.array([("f_" in m.name) for m in me.materials])[mi]                  # feuilles et mousse : on taille, sans étirer
    mousse = np.array([("mousse" in m.name) for m in me.materials])[mi]
    jette = souple & (((c[:, 1] * sens > 1.2) & (zc < 8.0)) | (mousse & (zc < 6.4)))
    # écorce : ni les branches basses loin du fût, ni les brindilles que l'allongement aurait étirées en fils
    li = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", li)
    debut = np.empty(nf, np.int32)
    me.polygons.foreach_get("loop_start", debut)
    zs = (V[:, 2])[li]
    etire = np.maximum.reduceat(zs, debut) - np.minimum.reduceat(zs, debut)
    z0s = zs - 4.2 * lisse((zs - .8) / 1.5)
    jette |= ~souple & (((c[:, 2] > .7) & (c[:, 2] < 2.6) & (np.hypot(c[:, 0], c[:, 1]) > 1.7)) | ((etire > 1.2) & (np.hypot(c[:, 0], c[:, 1]) > 1.4)))
    # l'écorce restée dans le volume remonte d'un mouvement doux
    d, z = V[:, 1] * sens, V[:, 2].copy()
    wz = lisse((z - .4) / 1.4)
    d = np.where(d > 2.0, 2.0 + (d - 2.0) * wz, d)                               # au ras du sol, les racines s'arrêtent au bord de la voie
    z2 = z + lisse((d - 1.25) / 1.2) * wz * np.maximum(0., 8.0 - z)
    d = np.where((z2 < 8.0) & (z2 > .1), np.minimum(d, 2.35), d)                     # filet de sécurité : rien dans le gabarit
    V[:, 1] = d * sens
    V[:, 2] = z2
    me.vertices.foreach_set("co", V.ravel())
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.flatnonzero(jette)], context="FACES")
    bm.to_mesh(me)
    bm.free()
    me.update()
    V = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", V)
    V = V.reshape(-1, 3)
    for i, mat in enumerate(me.materials):
        nom = mat.name.split(".")[0]
        me.materials[i] = bpy.data.materials.get(nom) or mat
        if me.materials[i].name != nom:
            me.materials[i].name = nom
    T.exporte(ob, f"gd_chene{n}t")
    for o in list(bpy.data.objects):
        if o not in avant:
            bpy.data.objects.remove(o)
    return V


def plante_chenes(T):
    g = random.Random(12)
    sommets = {(5): (chene_taille(T, 5, -1), -1), 6: (chene_taille(T, 6, 1), 1)}
    A = []
    for rang, (y, vers) in enumerate(RANGS):
        for i, x in enumerate(np.arange(-90, 91, 12.5)):
            x = float(x) + rang * 5.5 + g.uniform(-1.5, 1.5)
            if any(a - 4 < x < b + 4 for a, b in ((-58, -46), (46, 58))):
                continue
            n = 5 + (i + rang) % 2
            s = sommets[n][1]
            a = vers - s * math.pi / 2 + g.uniform(-.012, .012)    # le côté taillé (local s·y) tourné vers les voies
            e = g.uniform(.82, .95)
            A.append((n, x, y, a, e))
            met(f"gd_chene{n}t", x, y, 0., a, e)
            boite(T, (x - .55, y - .5, 0), (x + .55, y + .5, 4.))
    for x, y in ((-75, -38), (-64, 70), (20, 74), (40, 68), (92, -40), (-30, -76), (30, -78), (-100, 38), (100, 38), (70, 66), (-52, 60)):
        met(g.choice(("chene5", "chene6")), x, y, -.2, g.uniform(0, 6.28), g.uniform(.8, 1.1))
    h = random.Random(29)                                      # prolongement de la voûte le long du tramway
    for rang, (y, vers) in enumerate(RANGS):
        for sens in (-1, 1):
            for x in np.arange(96, 206, 12.5):
                x = sens * (float(x) + rang * 5.5 + h.uniform(-1.5, 1.5))
                if dans_rue(x, 4):
                    x = sens * (abs(x) + 9)
                if dans_rue(x, 3.5):
                    continue
                n = 5 + h.randrange(2)
                s = sommets[n][1]
                a, e = vers - s * math.pi / 2 + h.uniform(-.012, .012), h.uniform(.82, .95)
                A.append((n, x, y, a, e))
                met(f"gd_chene{n}t", x, y, 0., a, e)
                boite(T, (x - .55, y - .5, 0), (x + .55, y + .5, 4.))
    for x, y in ((-200, -40), (-150, -47), (-137, 40), (150, -46), (175, 77), (130, 77), (200, -38), (-175, 76), (-130, 76), (110, 76), (-110, -76), (150, -76),
                 (-160, -76), (200, 70), (-206, 48), (-90, 77), (86, 76)):
        met(h.choice(("chene5", "chene6")), x, y, -.2, h.uniform(0, 6.28), h.uniform(.75, 1.0))
    for k in range(180):                                       # rideau d'arbres au loin : on ne voit pas le bord du sol
        a = k * math.tau / 180
        met(f"cypres{g.choice((1, 3, 4, 5))}", 262 * math.cos(a) + g.uniform(-9, 9), 122 * math.sin(a) - 6 + g.uniform(-8, 8), -.3, g.uniform(0, 6.28), g.uniform(.6, .9))
    return A, sommets


def verifie_gabarit(T, A, sommets):
    """Aucun sommet d'arbre ni de mobilier dans le volume balayé par les voitures."""
    total = 0
    for n, x, y, a, e in A:
        V = sommets[n][0] * e
        c, s = math.cos(a), math.sin(a)
        X, Y, Z = x + c * V[:, 0] - s * V[:, 1], y + s * V[:, 0] + c * V[:, 1], V[:, 2]
        for v in VOIES:
            total += int(np.count_nonzero((np.abs(Y - v) < GABARIT["demi"]) & (Z > .2) & (Z < GABARIT["haut"]) & (np.abs(X) < X_TRAM + 8)))
    print(f"[gd] gabarit : {total} sommets de chênes dans le volume des voitures ({len(A)} arbres, ±{GABARIT['demi']} m, jusqu'à {GABARIT['haut']} m)", flush=True)
    return total


# ------------------------------------------------------------------ la vie
def vie(T, parcelles, interieurs):
    g = random.Random(31)
    F = [("Female_Adult_%02d" % i, "F") for i in (1, 2, 4, 5, 7, 9, 12, 14)]
    H = [("Male_Adult_%02d" % i, "M") for i in (1, 3, 5, 8, 11, 13, 17, 20)]

    def qui(sexe=None):
        L = F if sexe == "F" else H if sexe == "M" else F + H
        return L.pop(g.randrange(len(L)))

    def marcheur(pts, perso=None, clip="marche", v=1.15, **k):
        p, s = perso or qui()
        VIE["marcheurs"].append(dict(perso=p, sexe=s, clip=clip, v=v, pts=pts, **k))

    nord = [[-43, -2.7], [43, -2.7], [43, -1.3], [-43, -1.3]]
    marcheur(nord, decal=0.), marcheur(nord, clip="walk_stroll_02", v=.8, decal=.55)
    marcheur([[43, -23.2], [-43, -23.2], [-43, -22.2], [43, -22.2]], decal=.2)
    marcheur([[-44, 31.3], [44, 31.3], [44, 32.0], [-44, 32.0]], decal=.6, sac=True)
    marcheur([[47.2, -50], [47.2, 27], [48.0, 27], [48.0, -50]], clip="walk_neutral_02", v=1.25, decal=.3)
    marcheur(nord, decal=.3, chien="labrador", v=1.05)
    marcheur([[40, -23.0], [-40, -23.0], [-40, -21.9], [40, -21.9]], decal=.7, chien="shiba", v=1.0)
    # le facteur : de portail en portail, il entre jusqu'au perron et s'arrête
    tour = [[-44, -1.9]]
    for m, x, L, recul, px in parcelles:
        gx = x + px
        tour += [[gx, -1.9], [gx, 1.2], [gx, recul - 2.4, 4.0], [gx, 1.2], [gx, -1.9]]
    tour += [[44, -1.9], [44, -.9], [-44, -.9]]
    marcheur(tour, ("Delivery_Male_01", "M"), v=1.1, sac=True)
    # habitants : bercés sur les galeries, à l'étage, au jardin, au piano
    for k, (m, x, L, recul, px) in enumerate(parcelles):
        M = T.MAISONS[m]
        for i, fx in enumerate(M["fauteuils"]):
            y = recul + M["G"] - .85
            p = [x + fx, y, M["Z0"]]
            a = -math.pi / 2 + g.uniform(-.35, .35)
            if i == 0 or k % 2 == 0:
                q, s = qui()
                VIE["berceuses"].append(dict(p=p, cap=a, perso=q, sexe=s, clip=g.choice(("sit_chair_idle_neutral_01", "sit_chair_gestic_thoughtful", "sit_chair_idle_scratch_head"))))
            else:
                VIE["berceuses"].append(dict(p=p, cap=a, perso="", sexe="", clip=""))
        if M["style"] != "cottage":
            met("gd_m_ceiling_fan", x + M["X"][0], recul + M["G"] * .5, M["Z1"] - .36)
            met("gd_m_ceiling_fan", x + M["X"][-1], recul + M["G"] * .5, M["Z1"] - .36)
    m, x, L, recul, px = parcelles[2]
    M = T.MAISONS[m]
    q, s = qui("F")
    VIE["gens"].append(dict(perso=q, sexe=s, clip="salue_balcon", p=[x + 3.0, recul + M["G"] - 1.3, M["Z1"]], cap=-math.pi / 2, lieu="galerie"))
    m1, x1_, L1, r1, p1 = parcelles[1]
    q, s = qui("M")
    VIE["gens"].append(dict(perso=q, sexe=s, clip="accoude_balcon_1", p=[x1_ + 2.6, r1 + .42, T.MAISONS[m1]["Z1"]], cap=-math.pi / 2, lieu="galerie"))
    VIE["gens"].append(dict(perso="Gardener_Male_01", sexe="M", clip="peint", p=[-33 + 5.2, .75, .0], cap=-math.pi / 2, lieu="jardin", outil="pinceau"))
    for i, (m, x, L, recul, px) in enumerate(parcelles):
        P = interieurs[m]["points"].get("piano")
        if P and i == 2:                                        # une pianiste chez les voisins à colonnes
            q, s = qui("F")
            bx, by, bz = interieurs[m]["points"]["piano_banc"]
            VIE["gens"].append(dict(perso=q, sexe=s, clip="sit_chair_idle_neutral_01", p=[x + bx, recul + by, bz], cap=math.pi / 2, lieu="piano"))
        if P:
            VIE["sons"].append(dict(nom="musique_piano_bar_0", p=[x + P[0], recul + P[1], P[2]], rayon=2.5, portee=14. if i == 2 else 0.1, vol=.55 if i == 2 else 0.))
    # animaux
    VIE["chats"] += [dict(p=[13 + T.MAISONS["gd_maison_colonnes"]["X"][1], 9.0 + 1.6, 1.15], cap=-1.2, robe="roux", clip="dort"),
                     dict(p=[-11 - 5.0, -.0 + .0, .28 + 1.1], cap=0.2, robe="noir", clip="assis"),
                     dict(p=[34 + 1.0, 5.5 + 1.3, .75], cap=-1.8, robe="tigre", clip="toilette")]
    VIE["pigeons"] = [[g.uniform(-9, -4), g.uniform(-2.9, -1.0), .03] for _ in range(6)] + [[g.uniform(20, 26), g.uniform(-9.6, -7.4), .0] for _ in range(5)]
    VIE["ecureuils"] = [dict(pts=[[-42, .0, 1.5], [-36, .0, 1.45], [-35, .0, 1.45]]), dict(pts=[[6, -6.6, .1], [9, -7.6, .05], [12, -6.9, .1], [8, -6.0, .1]]),
                        dict(pts=[[-18, -18.0, .1], [-14, -17.2, .05], [-16, -18.6, .1]]), dict(pts=[[26, 1.6, .03], [22, 3.0, .03], [24, 5.0, .03]])]
    VIE["oiseaux"] = [[-20, -12, 14], [15, 8, 17], [40, -20, 15]]
    # véhicules : la calèche fait le tour du pâté de maisons, le cycliste l'autre
    VIE["vehicules"] = [dict(genre="caleche", v=1.9, z=-.14, pts=[[-50.5, -4.85], [50.5, -4.85], [50.5, 34.7], [-50.5, 34.7]], cocher="Male_Adult_09"),
                        dict(genre="velo", v=3.6, z=-.14, pts=[[53.5, -19.85], [-53.5, -19.85], [-53.5, -56.6], [53.5, -56.6]], cycliste="Female_Adult_07")]


def quartier(T, interieurs, meubles):
    ecureuil(T)
    rues(T)
    A, sommets = plante_chenes(T)
    met("gd_rue", 0, 0), met("gd_herbe_loin", 0, 0)
    fautes = verifie_gabarit(T, A, sommets)
    parcelles = [("gd_maison_tourelle", -33., 20., 8.5, 0.), ("gd_maison_fonte", -11., 22., 7.5, -2.6), ("gd_maison_colonnes", 13., 24., 9.0, 0.), ("gd_cottage", 34., 17., 5.5, 0.)]
    jardins = {}
    for k, (m, x, L, recul, px) in enumerate(parcelles):
        M, I = T.MAISONS[m], interieurs[m]
        jardins[k] = jardin(T, f"gd_jardin{k}", L, recul, px, 20 + k, M["style"])
        court = m.replace("gd_maison_", "").replace("gd_", "")
        met(f"gd_jardin{k}", x, 0)
        pose_boites(jardins[k], x, 0.)
        met(m, x, recul), met(f"gd_vitre_{court}__verre", x, recul)
        pose_boites(M["boites"], x, recul), pose_boites(I["boites"], x, recul)
        for n in I["mailles"]:
            met(n, x, recul)
        for n, cx, cy, cz, a, e in I["copies"]:
            met(n, x + cx, recul + cy, cz, a, e)
        LAMPES.extend(dict(p=[x + q["p"][0], recul + q["p"][1], q["p"][2]], w=q["w"], n=q["n"]) for q in I["lampes"])
        LAMPES.append(dict(p=[x + px, recul + 1.0, 4.2], w=18., n="galerie"))
        PORTES.append(dict(p=[x + M["porte"]["p"][0], recul + M["porte"]["p"][1], M["porte"]["p"][2]], w=M["porte"]["w"], maille=M["porte"]["maille"]))
        b = I["boite"]
        MAISONS_Q.append(dict(nom=court, min=[x + b[0][0], recul + b[0][1], 0.], max=[x + b[1][0], recul + b[1][1], b[1][2]]))
    for k, (m, x, L, recul, px) in enumerate(parcelles):      # en face : les mêmes maisons retournées, fermées
        M = T.MAISONS[m]
        court = m.replace("gd_maison_", "").replace("gd_", "")
        X, y0 = -x, -24.7
        met(f"gd_jardin{k}", X, y0, 0, math.pi)
        pose_boites(jardins[k], X, y0, math.pi)
        met(m, X, y0 - recul, 0, math.pi), met(f"gd_vitre_{court}", X, y0 - recul, 0, math.pi)
        d = M["porte"]["p"]
        met(M["porte"]["maille"], X - d[0], y0 - recul - d[1], d[2], math.pi)
        T.coll((X - M["W"] / 2, y0 - recul - M["G"] - M["D"], 0), (X + M["W"] / 2, y0 - recul, M["Z2"]), BOITES)
    vie(T, parcelles, interieurs)
    g = random.Random(8)
    for k, (m, x, L, recul, px) in enumerate(parcelles):      # plantes exotiques : modules de la ville
        for s in (-1, 1):
            met(f"/Game/Ville/Modules/SM_banana{g.randrange(3)}", x + s * (L / 2 - 1.6), recul + 3.5, 0, g.uniform(0, 6.28), g.uniform(.9, 1.25))
            met(f"/Game/Ville/Modules/SM_pot_porte{g.randrange(4)}", x + px + s * 1.25, recul - .2, 0, 0, 1.)
        met("/Game/Ville/Modules/SM_palm%d" % (k % 2), x + (L / 2 - 2.0) * (1 if k % 2 else -1), recul + 9., 0, g.uniform(0, 6.28), 1.1)
    for n in VIE["gens"]:
        pass
    for x, y in ((-55.5, -5), (55.5, -20)):
        T.coll((x, y, 0), (x + .1, y + .1, .1), BOITES)
    hors = limites(T)
    lieux = [dict(nom="Avenue des Chênes", texte="Les chênes verts font une voûte au-dessus du tramway.", p=[-2, -2], cap=math.pi),
             dict(nom="La maison à la fonte", texte="Deux galeries de fer forgé. La porte est ouverte.", p=[-13.6, 2.5], cap=math.pi / 2),
             dict(nom="La maison à colonnes", texte="On entend un piano.", p=[13, 3.5], cap=math.pi / 2),
             dict(nom="La tourelle", texte="Une maison d'angle à toit en poivrière.", p=[-33, 3], cap=math.pi / 2),
             dict(nom="Le cottage rose", texte="Volets turquoise et fauteuils à bascule.", p=[34, 2], cap=math.pi / 2)]
    return dict(format=1, boites_hors_monde=hors, copies=COPIES, boites=BOITES, lampes=LAMPES, portes=PORTES, maisons=MAISONS_Q, vie=VIE, lieux=lieux, gabarit=dict(GABARIT, fautes=fautes, voies=list(VOIES)),
                transversales=[[a + 2.5, b - 2.5] for a, b in TRANS], vitesse_tram=7.5,
                tram=dict(voies=list(VOIES), x=X_TRAM, arrets=list(ARRETS), boites=T.gd_tram.BOITES, sieges=T.gd_tram.SIEGES, perche=[3.2, 0, 4.06]),
                depart=dict(p=[-13.6, -2.0, .1], cap=math.pi / 2))
