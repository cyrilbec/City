"""Pièces propres aux manoirs visitables de l'agrandissement (salon bleu nuit à arches de brique et son bar, salle de bal, salon rose) et le jardin
public des Camélias. Les pièces suivent la signature de gd_interieur._salon / _manger : C est le Chantier de la maison."""
import math
import random

import numpy as np

import gd_abords
import gd_interieur as I
import gd_lieux_base as T
import gd_manoirs as M

GLOBE = T.uni("gd_globe_opale", (.9, .82, .66), .3, 0., 2.6)
BRIQUE_I = T.tex("gd_brique_salon", "large_red_bricks", (.34, .14, .085), .8, .85)
SOL_GRIS = T.uni("gd_sol_damier_gris", (.16, .17, .18), .14)
SOL_OCRE = T.uni("gd_sol_damier_ocre", (.34, .23, .10), .14)
SOL_CREME = T.uni("gd_sol_damier_creme", (.46, .42, .33), .14)
CUIR_F = T.uni("gd_cuir_fauve", (.33, .15, .050), .42)
VELOURS_G = T.uni("gd_velours_gris_bleu", (.045, .062, .085), .85)
VELOURS_M = T.uni("gd_velours_moutarde", (.42, .24, .040), .8)
BOIS_F = T.tex("gd_bois_bar", "dark_wood", (.19, .08, .032), 1.3, .22)
LIQ = [T.uni(f"gd_flacon_{k}", c, .08) for k, c in enumerate(((.02, .12, .06), (.25, .09, .012), (.55, .42, .18), (.015, .03, .10), (.18, .012, .02)))]


def damier(T_, B, x0, x1, y0, y1, z, a, b, pas=.55):
    nx, ny = max(1, round((x1 - x0) / pas)), max(1, round((y1 - y0) / pas))
    for i in range(nx):
        for j in range(ny):
            xa, xb = x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx
            ya, yb = y0 + (y1 - y0) * j / ny, y0 + (y1 - y0) * (j + 1) / ny
            T.pan(B, [(xa, ya, z), (xb, ya, z), (xb, yb, z), (xa, yb, z)], a if (i + j) % 2 else b)


def arche_brique(B, axe, face, sens, c, w, z, zn, ep=.09, piliers=True):
    """Arc de brique en saillie d'une face de mur (axe 1 : mur le long de y) : piédroits, claveaux et clef. c, w : milieu et ouverture ; zn : naissance."""
    def P(u, h, e):
        return (face + sens * e, u, h) if axe == 1 else (u, face + sens * e, h)
    r = w / 2
    if piliers:
        for s in (-1, 1):
            u = c + s * (r + .14)
            for k, zz in enumerate(np.arange(z, zn - .01, .09)):
                B.poutre(P(u - .14, zz + .04, ep / 2), P(u + .14, zz + .04, ep / 2), ep, .082, BRIQUE_I)
            B.poutre(P(u - .17, zn + .02, ep / 2 + .01), P(u + .17, zn + .02, ep / 2 + .01), ep + .03, .07, T.MARBRE)
    n = max(14, int(math.pi * (r + .14) / .1))
    for k in range(n):
        a0, a1 = math.pi * k / n, math.pi * (k + .9) / n
        am = (a0 + a1) / 2
        B.poutre(P(c + (r + .02) * math.cos(am), zn + .06 + (r + .02) * math.sin(am), ep / 2), P(c + (r + .28) * math.cos(am), zn + .06 + (r + .28) * math.sin(am), ep / 2), max(.05, (r + .14) * math.pi / n * .88), ep, BRIQUE_I, haut=(1, 0, 0) if axe == 1 else (0, 1, 0))
    B.poutre(P(c, zn + r + .0, ep / 2 + .02), P(c, zn + r + .36, ep / 2 + .02), .13, .16, T.MARBRE, haut=((1, 0, 0) if axe == 1 else (0, 1, 0)))


def lustre_globes(C, x, y, zp, r=.62, n=10, w=16.):
    """Lustre de laiton à deux couronnes de globes d'opale."""
    B = C.F
    B.tube([(x, y, zp), (x, y, zp - .55)], .014, T.LAITON, 6)
    B.tourne(x, y, [(zp - .04, .12), (zp - .005, .09)], T.LAITON, 14)
    B.tourne(x, y, [(zp - .9, .03), (zp - .8, .085), (zp - .6, .05), (zp - .52, .018)], T.LAITON, 12)
    for couronne, (rr, z, m) in enumerate(((r, zp - .72, n), (r * .55, zp - .52, n // 2 + 1))):
        for k in range(m):
            a = k * math.tau / m + couronne * .3
            px, py = x + rr * math.cos(a), y + rr * math.sin(a)
            B.tube([(x, y, z - .08), (x + rr * .5 * math.cos(a), y + rr * .5 * math.sin(a), z - .14), (px, py, z)], .012, T.LAITON, 5)
            B.tourne(px, py, [(z - .01, .025), (z + .02, .05)], T.LAITON, 8)
            B.tourne(px, py, [(z + .02, .03), (z + .05, .062), (z + .1, .075), (z + .15, .062), (z + .18, .03), (z + .19, .002)], GLOBE, 12)
    C.lampe(x, y, zp - 1.05, w)


def canape(B, x, y, z, a, L=2.1, mat=VELOURS_G, coussin=VELOURS_M):
    """Canapé bas et arrondi, pieds de laiton ; regarde vers a."""
    S = T.local((x, y, z), a + math.pi / 2)
    S.boite((-L / 2, -.42, .16), (L / 2, .42, .36), mat)
    for k in range(3):
        u0, u1 = -L / 2 + .1 + k * (L - .2) / 3, -L / 2 + .1 + (k + 1) * (L - .2) / 3
        S.boite((u0 + .015, -.44, .36), (u1 - .015, .2, .47), mat)
        S.tube([(u0 + .05, -.44, .46), (u1 - .05, -.44, .46)], .035, mat, 8)
    for k in range(9):
        u0, u1 = -L / 2 + k * L / 9, -L / 2 + (k + 1) * L / 9
        h = .84 + .05 * math.sin(math.pi * (k + .5) / 9)
        S.boite((u0, .2, .36), (u1, .42, h), mat)
        S.tube([((u0 + u1) / 2, .3, .36), ((u0 + u1) / 2, .3, h)], (u1 - u0) / 2 + .005, mat, 8)
    for s in (-1, 1):
        S.tube([(s * (L / 2 - .02), -.42, .52), (s * (L / 2 - .02), .36, .6)], .11, mat, 10)
        S.boite((min(s * (L / 2 - .11), s * (L / 2 + .06)), -.42, .16), (max(s * (L / 2 - .11), s * (L / 2 + .06)), .42, .52), mat)
        S.boite((s * (L / 2 - .5) - .2, .03, .48), (s * (L / 2 - .5) + .2, .18, .78), coussin)
        for v in (-.36, .36):
            S.tourne(s * (L / 2 - .1), v, [(0, .014), (.16, .03)], T.LAITON, 8)
    T.ajoute(B, S)


def table_basse(B, x, y, z, r=.45):
    B.tourne(x, y, [(z, r * .6), (z + .03, r * .55), (z + .045, .03), (z + .36, .03)], T.LAITON, 16)
    B.tourne(x, y, [(z + .36, r), (z + .4, r * 1.02), (z + .405, .002)], T.MARBRE_GRIS, 24)
    B.tourne(x + .12, y - .08, [(z + .405, .09), (z + .5, .06), (z + .58, .1)], T.PORCELAINE, 14)
    g = random.Random(int(x * 100) % 997)
    T.feuillage(B, g, (x + .12, y - .08, z + .68), (.13, .13, .1), 45, [T.FL_BLANC], (.03, .055))
    for k in range(3):
        B.boite((x - .2, y + .02 + k * .006, z + .405 + k * .028), (x + .02, y + .18, z + .43 + k * .028), LIQ[k])


def tableau(C, axe, face, sens, c, z, w, h, k=0):
    def P(u, q, e):
        return (face + sens * e, u, q) if axe == 1 else (u, face + sens * e, q)
    B = C.B
    for a, b in ((P(c - w / 2 - .08, z - .04, .03), P(c + w / 2 + .08, z - .04, .03)), (P(c - w / 2 - .08, z + h + .04, .03), P(c + w / 2 + .08, z + h + .04, .03)),
                 (P(c - w / 2 - .04, z - .08, .03), P(c - w / 2 - .04, z + h + .08, .03)), (P(c + w / 2 + .04, z - .08, .03), P(c + w / 2 + .04, z + h + .08, .03))):
        B.poutre(a, b, .06, .075, T.OR)
    V = [P(c - w / 2, z, .03), P(c + w / 2, z, .03), P(c + w / 2, z + h, .03), P(c - w / 2, z + h, .03)]
    B.faces(V, [(0, 1, 2, 3)], [[(0, 0), (1, 0), (1, 1), (0, 1)]], C.T.TOILES[k % 3])


def salon_nuit(C, xa, xb, ya, yb, z, zp, cote_ext, fy):
    """Salon bleu nuit : arches de brique autour des fenêtres et des passages, canapés gris bleu, fauteuils fauves, sol en damier, lustre à globes."""
    T_, F, B = C.T, C.F, C.B
    xe = xa if cote_ext < 0 else xb
    s = -cote_ext
    face = xe + s * .045
    damier(T_, B, xa + .04, xb - .04, ya + .04, yb - .04, z + .008, SOL_GRIS, SOL_CREME)
    # arches de brique sur le mur extérieur, autour de chaque fenêtre de la pièce
    ys = sorted({y for y, w, za, zt in C.m["cote"] if ya + .6 < y < yb - .6 and za < z + 1.5})
    for y in ys:
        arche_brique(B, 1, face, s, y, 1.3, z, z + 2.45)
    # pan de brique entre deux fenêtres, grand tableau
    for y0, y1 in zip(ys[:-1], ys[1:]):
        if y1 - y0 > 2.0:
            T_.monde(B, (min(face, face + s * .05), y0 + .95, z), (max(face, face + s * .05), y1 - .95, z + 3.0), BRIQUE_I)
            tableau(C, 1, face + s * .05, s, (y0 + y1) / 2, z + 1.35, min(1.3, y1 - y0 - 2.3), 1.0, 1)
    # l'ouverture vers le bar, au fond
    arche_brique(B, 0, yb - .085, -1, (xa + xb) / 2, 2.45, z, z + 2.45, .1, True)
    cx = (xa + xb) / 2 + s * .1
    cy = fy + .3
    I.tapis(T_, B, cx - 1.7, cy - 1.6, cx + 1.7, cy + 1.6, z + .012, VELOURS_G)
    C.pose("sofa_03", cx - s * 1.5, cy, z, 0. if s > 0 else math.pi, .95)
    T_.coll((cx - s * 1.45 - .45, cy - 1.1, z), (cx - s * 1.45 + .45, cy + 1.1, z + .8), C.K)
    table_basse(F, cx, cy, z)
    T_.coll((cx - .45, cy - .45, z), (cx + .45, cy + .45, z + .45), C.K)
    for dy in (-.85, .85):
        C.pose("ArmChair_01", cx + s * 1.3, cy + dy, z, math.pi if s > 0 else 0.)
    C.pose("Sofa_01", cx + s * .1, cy - 1.95, z, math.pi / 2, .95)
    T_.coll((cx + s * .1 - .9, cy - 2.4, z), (cx + s * .1 + .9, cy - 1.5, z + .8), C.K)
    for x, y in ((xe + s * .55, ya + .55), (xe + s * .55, yb - .55)):
        C.pose("potted_plant_04", x, y, z, 0., 3.2, False)
    lustre_globes(C, cx, cy, zp, .72, 12, 14.)
    for y in (ya + 1.0, yb - 1.0):                           # appliques
        x = xe + s * .2
        F.tourne(x, y, [(z + 2.1, .03), (z + 2.16, .08), (z + 2.24, .085), (z + 2.3, .03)], GLOBE, 10)
        F.tube([(xe + s * .05, y, z + 2.05), (x, y, z + 2.1)], .012, T_.LAITON, 5)


def bar(C, xa, xb, ya, yb, z, zp):
    """Le bar : comptoir cannelé à dessus de marbre, étagères à flacons devant un miroir, tabourets, suspensions de cuivre."""
    T_, F, B = C.T, C.F, C.B
    g = random.Random(31)
    damier(T_, B, xa + .04, xb - .04, ya + .04, yb - .04, z + .008, SOL_GRIS, SOL_OCRE, .4)
    x0, x1 = xa + 1.0, xb - .7
    yc = yb - 1.25
    B.boite((x0, yc - .28, z), (x1, yc + .28, z + 1.04), BOIS_F)
    for x in np.arange(x0 + .04, x1, .085):
        F.tube([(float(x), yc - .295, z + .12), (float(x), yc - .295, z + .98)], .034, BOIS_F, 8)
    F.boite((x0 - .08, yc - .42, z + 1.04), (x1 + .08, yc + .32, z + 1.1), T_.MARBRE)
    F.tube([(x0, yc - .44, z + .18), (x1, yc - .44, z + .18)], .022, T_.LAITON, 8)
    for x in np.arange(x0 + .1, x1, .8):
        F.tube([(float(x), yc - .44, z + .18), (float(x), yc - .28, z + .24)], .014, T_.LAITON, 6)
    T_.coll((x0 - .08, yc - .44, z), (x1 + .08, yc + .32, z + 1.1), C.K)
    # arrière-bar : miroir, étagères, flacons
    B.boite((x0 - .2, yb - .1, z + .05), (x1 + .2, yb - .06, z + 3.0), BOIS_F)
    B.boite((x0, yb - .115, z + 1.15), (x1, yb - .105, z + 2.75), T_.MIROIR)
    F.boite((x0 - .2, yb - .42, z), (x1 + .2, yb - .1, z + .95), BOIS_F)
    F.boite((x0 - .24, yb - .46, z + .95), (x1 + .24, yb - .1, z + 1.0), T_.MARBRE_GRIS)
    for zz in (1.55, 2.05, 2.55):
        F.boite((x0, yb - .3, z + zz), (x1, yb - .1, z + zz + .03), T_.LAITON)
        x = x0 + .12
        while x < x1 - .1:
            T_.bouteille(F, x, yb - .2, z + zz + .03, g.choice(LIQ), g.uniform(.24, .34), g.uniform(.032, .048))
            x += g.uniform(.1, .2)
    for x in np.arange(x0 + .25, x1 - .1, .5):
        T_.bouteille(F, float(x), yb - .27, z + 1.0, g.choice(LIQ), .3)
    for x in np.arange(x0 + .4, x1 - .2, .75):
        x = float(x)
        F.tourne(x, yc - .75, [(z, .2), (z + .025, .18), (z + .04, .025), (z + .72, .025)], T_.LAITON, 14)
        F.tourne(x, yc - .75, [(z + .72, .17), (z + .78, .19), (z + .81, .17), (z + .82, .002)], CUIR_F, 18)
        T_.anneau(F, (x, yc - .75, z + .28), .12, T_.LAITON)
        T_.coll((x - .18, yc - .93, z), (x + .18, yc - .57, z + .82), C.K)
        F.tourne(x - .1, yc - .1, [(z + 1.1, .035), (z + 1.11, .008), (z + 1.2, .008), (z + 1.21, .04), (z + 1.28, .045)], T_.MIROIR, 10)
    for x in np.linspace(x0 + .5, x1 - .5, 3):
        x = float(x)
        F.tube([(x, yc, zp), (x, yc, z + 2.55)], .006, T_.LAITON, 4)
        F.tourne(x, yc, [(z + 2.56, .02), (z + 2.5, .05), (z + 2.36, .15), (z + 2.22, .165), (z + 2.12, .12), (z + 2.09, .08)], T_.CUIVRE, 20)
        F.tourne(x, yc, [(z + 2.1, .002), (z + 2.11, .055), (z + 2.15, .03)], GLOBE, 10)
        C.lampe(x, yc - .1, z + 1.95, 4.5)
    for x, y in ((xa + 1.2, ya + 1.1), (xb - 1.2, ya + 1.1)):
        T_.table_ronde(F, x, y, z, .34, T_.MARBRE)
        for a, dx in ((0., -.6), (math.pi, .6)):
            T_.chaise(F, x + dx, y, z, a)
        F.tourne(x, y, [(z + .75, .035), (z + .83, .02)], T_.LAITON, 8)
        F.tourne(x, y, [(z + .83, .06), (z + .93, .03)], T_.ABATJOUR, 10)
        T_.coll((x - .4, y - .4, z), (x + .4, y + .4, z + .75), C.K)
    arche_brique(B, 0, ya + .085, 1, (xa + xb) / 2, 2.45, z, z + 2.45, .1, True)
    C.lampe((xa + xb) / 2, ya + 1.4, zp - .5, 8.)


def salon_bal(C, xa, xb, ya, yb, z, zp, cote_ext, fy):
    """Salle de bal et de musique : parquet ciré dégagé, piano, chaises le long des murs, deux lustres, miroirs et candélabres."""
    T_, F, B = C.T, C.F, C.B
    xe = xa if cote_ext < 0 else xb
    s = -cote_ext
    vers = 0. if s > 0 else math.pi
    I.cheminee_int(T_, F, xe + s * .04, fy, z, vers)
    T_.coll((min(xe, xe + s * .46), fy - .86, z), (max(xe, xe + s * .46), fy + .86, z + 1.25), C.K)
    C.pose("ornate_mirror_01", xe + s * .09, fy, z + 1.5, vers, 2.2, False)
    for d in (-.6, .6):
        C.pose("brass_candleholders", xe + s * .28, fy + d, z + 1.25, vers, .6, False)
    px_, py = (xb - .9) if s > 0 else (xa + .9), yb - 1.5
    I.piano(T_, F, px_, py, z, math.pi / 2)
    T_.coll((px_ - .75, py - .5, z), (px_ + .75, py + 1.33, z + 1.05), C.K)
    C.points["piano"] = [px_, py, z + 1.0]
    C.points["piano_banc"] = [px_, py - .97, z]
    for y in np.arange(ya + 1.0, yb - 1.0, .9):
        if abs(y - fy) > 1.4:
            C.pose("dining_chair_02", xe + s * .4, float(y), z, vers, 1., False)
    I.tapis(T_, B, (xa + xb) / 2 - 1.5, ya + 1.2, (xa + xb) / 2 + 1.5, yb - 1.4, z + .006, T_.TAPIS_OR)
    for x in C.m["X"]:
        if xa + .5 < x < xb - .5:
            I.rideaux(T_, F, x, ya + .02, z, 2.9, T_.VELOURS_OCRE)
    for y in (ya + 1.7, yb - 1.7):
        C.lustre("Chandelier_03", (xa + xb) / 2, y, zp, 10.)
    for x, y in ((xa + .5, ya + .5), (xb - .5, ya + .5)):
        F.tourne(x, y, [(z, .18), (z + .05, .1), (z + .9, .05), (z + .98, .16), (z + 1.0, .15)], T_.OR, 14)
        urne = random.Random(int(x * 10) % 91)
        T_.feuillage(F, urne, (x, y, z + 1.3), (.26, .26, .28), 300, [T_.FL_BLANC, T_.BUIS], (.02, .04))


def salon_rose(C, xa, xb, ya, yb, z, zp, cote_ext, fy):
    """Le salon ordinaire des maisons à intérieur, enrichi : bouquets, consoles dorées et grand portrait."""
    I._salon_base(C, xa, xb, ya, yb, z, zp, cote_ext, fy)
    T_, F, B = C.T, C.F, C.B
    g = random.Random(9)
    xe = xa if cote_ext < 0 else xb
    s = -cote_ext
    for y in (fy - 1.55, fy + 1.55):
        x = xe + s * .38
        F.tourne(x, y, [(z, .22), (z + .05, .16), (z + .72, .05), (z + .76, .24), (z + .8, .23)], T_.OR, 18)
        F.tourne(x, y, [(z + .8, .08), (z + .88, .12), (z + 1.0, .07), (z + 1.06, .1)], T_.PORCELAINE, 14)
        T_.feuillage(F, g, (x, y, z + 1.24), (.23, .23, .2), 340, [T_.FL_ROSE, T_.FL_BLANC, T_.BUIS], (.016, .032))
        T_.coll((x - .25, y - .25, z), (x + .25, y + .25, z + .8), C.K)


I._salon_base = I._salon                                     # gardé avant que gd_extension ne remplace _salon


# ------------------------------------------------------------------ le jardin des Camélias (lot de 72 m x 30 m)
def square(_, nom):
    g, B, V = random.Random(64), T.Bois(), T.Bois()
    K = T.lot(nom)["boites"]
    X0, X1, P = -36., 36., 30.
    T.monde(B, (X0, 0, -.2), (X1, P, .02), T.HERBE)

    def allee(x0, y0, x1, y1):
        T.monde(B, (x0, y0, 0), (x1, y1, .034), T.PAVE)
        for a, b in (((x0 - .12, y0), (x0, y1)), ((x1, y0), (x1 + .12, y1))):
            if x1 - x0 < y1 - y0:
                T.monde(B, (*a, 0), (*b, .085), T.BRIQUE)
        if x1 - x0 >= y1 - y0:
            for yy in (y0 - .12, y1):
                T.monde(B, (x0, yy, 0), (x1, yy + .12, .085), T.BRIQUE)

    allee(-7.0, -.05, -4.0, 24.0), allee(4.0, -.05, 7.0, 24.0), allee(-4.0, 2.6 - 2.0, 4.0, 2.0), allee(-4.0, 22.6, 4.0, 24.0), allee(-28.0, 12.0, -7.0, 14.0), allee(7.0, 12.0, 28.0, 14.0)
    # grille sur la rue, deux portails
    for a, b in ((X0 + .2, -7.2), (-3.8, 3.8), (7.2, X1 - .2)):
        M.grille(B, g, a, b, "gothique")
        T.coll((a, -.16, 0), (b, .16, 1.55), K)
    for x in (-7.3, -3.9, 3.9, 7.3, X0 + .2, X1 - .2):
        h = M.pilier(B, x, 0, "lances")
        T.lanterne(B, x, 0, h + .36)
        T.coll((x - .25, -.25, 0), (x + .25, .25, h), K)
    for x in (-7.3, 7.3):
        T.lot(nom)["lampes"].append((x, -.05, 2.3, 10., "reverbere"))
    # bassin rond près de l'entrée, puis le long miroir d'eau
    M.margelle(B, 0, 5.3, 2.2, M.PIERRE_C, 36, .4)
    for k in range(14):
        a = k * math.tau / 14
        B.tube([(q * math.cos(a), 5.3 + q * math.sin(a), z) for q, z in ((2.0, .34), (1.45, 1.05), (.9, 1.15), (.4, .8), (.2, .32))], .009, T.JET, 4)
    B.tube([(0, 5.3, .3), (0, 5.3, 2.0), (.02, 5.3, 2.35)], [.035, .016, .004], T.JET, 6)
    T.coll((-2.3, 3.0, 0), (2.3, 7.6, .5), K)
    M.bassin_long(B, g, 0, 9.4, 21.4, 2.6)
    T.coll((-1.6, 9.1, 0), (1.6, 21.7, .35), K)
    T.lot(nom)["vie"].setdefault("sons", []).extend([dict(nom="fontaine_0", p=[0, 5.3, 1.0], rayon=1.5, portee=18., vol=.55), dict(nom="jet_eau_0", p=[0, 15.0, .8], rayon=2., portee=12., vol=.3)])
    # murs de brique à piliers de part et d'autre de l'entrée du miroir (vasques au sommet)
    for s in (-1, 1):
        x0, x1 = sorted((s * 7.6, s * 16.0))
        T.monde(B, (x0, 8.0, 0), (x1, 8.3, 1.15), T.VIEILLE_BRIQUE)
        T.monde(B, (x0 - .05, 7.95, 1.15), (x1 + .05, 8.35, 1.24), M.PIERRE_C)
        T.coll((x0, 7.95, 0), (x1, 8.35, 1.3), K)
        for x in (s * 7.8, s * 15.8):
            T.monde(B, (x - .32, 7.83, 0), (x + .32, 8.47, 2.3), T.VIEILLE_BRIQUE)
            T.monde(B, (x - .4, 7.75, 2.3), (x + .4, 8.55, 2.45), M.PIERRE_C)
            M.urne(B, x, 8.15, 2.45, M.PIERRE_C, 1.1)
            T.feuillage(V, g, (x, 8.15, 3.2), (.34, .34, .24), 130, [g.choice(M.MASSIFS), T.BUIS], (.045, .085))
        T.lierre(V, g, (x0 + .5, 7.97), (x1 - .5, 7.97), 1.2, 0, 900)
    # parterres de buis et de fleurs
    for s in (-1, 1):
        for y0, y1 in ((1.3, 6.8), (9.6, 11.4), (15.0, 21.4)):
            a, b = sorted((s * 8.0, s * 20.0))
            for p, q in (((a, y0), (b, y0)), ((b, y0), (b, y1)), ((b, y1), (a, y1)), ((a, y1), (a, y0))):
                M.buis(V, g, p, q, .4, .34, 60)
            fl = g.choice(M.MASSIFS)
            for _ in range(int((b - a) * (y1 - y0) * 1.1)):
                x, y = g.uniform(a + .4, b - .4), g.uniform(y0 + .4, y1 - .4)
                T.feuillage(V, g, (x, y, .14), (.26, .26, .12), 26, [T.BUIS], (.045, .09))
                if g.random() < .7:
                    T.feuillage(V, g, (x, y, .3), (.22, .22, .08), 28, [fl], (.032, .06))
        for y in (2.0, 9.0, 16.0, 23.0):
            M.urne(B, s * 3.55, y, .03, M.PIERRE_C, 1.2)
            T.coll((s * 3.55 - .25, y - .25, 0), (s * 3.55 + .25, y + .25, .7), K)
            T.feuillage(V, g, (s * 3.55, y, .86), (.2, .2, .13), 80, [g.choice(M.MASSIFS)], (.035, .065))
    # arbres
    for x, y in ((-23, 4.5), (23, 4.5), (-25, 20), (25, 20), (-31, 9), (31, 9)):
        gd_abords.magnolia(T, V, g, x, y)
    for x, y in ((-12, 5), (12, 5), (-12, 19), (12, 19), (-32, 25), (32, 25), (-19, 27), (19, 27)):
        M.crepe(V, g, x, y, g.choice((T.FL_ROSE, T.FL_BLANC, T.FL_MAUVE, T.FL_ROUGE)), 3.6)
    for x, y in ((-10.5, 27), (10.5, 27), (-33, 3), (33, 3)):
        T.palmier(V, g, x, y, 5.4)
        T.coll((x - .2, y - .2, 0), (x + .2, y + .2, 3.), K)
    for x in np.arange(-34, 35, 1.6):
        gd_abords.camelia(T, V, g, float(x), P - .9)
    # pavillon blanc au bout du miroir
    T.monde(B, (-6.0, 24.2, 0), (6.0, 29.0, .5), M.PIERRE_C)
    for k in range(3):
        T.monde(B, (-3.0, 23.3 + .3 * k, 0), (3.0, 24.25, .165 * (k + 1)), M.PIERRE_C)
    T.rampe(-3.0, 3.0, 23.1, 24.0, 0, .5, K)
    T.coll((-6.0, 24.2, 0), (6.0, 29.0, .5), K)
    for x in (-5.4, -3.25, -1.1, 1.1, 3.25, 5.4):
        M.colonne(B, x, 24.7, .5, 4.2, .2, T.BOISERIE, "ionique")
        M.colonne(B, x, 28.5, .5, 4.2, .2, T.BOISERIE, "dorique")
        T.coll((x - .26, 24.45, .5), (x + .26, 24.95, 4.2), K)
    T.coll((-6.0, 28.7, .5), (6.0, 29.0, 4.2), K)
    B.boite((-5.9, 24.35, 4.2), (5.9, 28.85, 4.55), T.BOISERIE)
    B.boite((-6.15, 24.1, 4.55), (6.15, 29.1, 4.68), T.BOISERIE)
    for x in np.arange(-5.9, 5.95, .26):
        B.boite((float(x) - .06, 24.16, 4.42), (float(x) + .06, 24.35, 4.55), T.BOISERIE)
    T.pan(B, [(-6.0, 24.3, 4.68), (6.0, 24.3, 4.68), (0, 24.3, 6.2)], T.BOISERIE)
    for a, b in (((-6.2, 4.68), (0, 6.3)), ((0, 6.3), (6.2, 4.68))):
        B.poutre((a[0], 24.2, a[1]), (b[0], 24.2, b[1]), .25, .14, T.BOISERIE)
    T.pan(B, [(-6.2, 24.1, 4.7), (0, 24.1, 6.32), (0, 29.1, 6.32), (-6.2, 29.1, 4.7)], T.ARDOISE)
    T.pan(B, [(0, 24.1, 6.32), (6.2, 24.1, 4.7), (6.2, 29.1, 4.7), (0, 29.1, 6.32)], T.ARDOISE)
    M.urne(B, 0, 24.3, 6.3, M.PIERRE_C, 1.0)
    T.lanterne(B, 0, 26.6, 3.3)
    T.lot(nom)["lampes"].append((0, 26.2, 3.3, 22., "galerie"))
    # bancs, et ceux qui s'y reposent
    bancs = [(-9.0, 13.0 - 1.7, math.pi / 2), (9.0, 14.6, -math.pi / 2), (-3.7, 12.5, 0.), (3.7, 18.0, math.pi), (-3.0, 27.6, -math.pi / 2), (3.0, 27.6, -math.pi / 2)]
    for k, (x, y, cap) in enumerate(bancs):
        z = .5 if y > 24 else .02
        T.banc(B, x, y, z, cap + math.pi / 2 + math.pi, 1.6, M.VOLET_SAPIN)
        T.coll((x - .5, y - .5, z), (x + .5, y + .5, z + .5), K)
        if k % 2 == 0:
            T.lot(nom)["vie"].setdefault("assis", []).append(dict(p=[x, y, z + .46], cap_rad=cap, lieu="jardin"))
    K += gd_abords.BOITES
    gd_abords.BOITES.clear()
    T.ecrit("gd_jardin_square", B)
    T.ecrit("gd_jardin_square_vegetation", V)
    T.lot(nom)["modules"] += ["gd_jardin_square", "gd_jardin_square_vegetation"]
