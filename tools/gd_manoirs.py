"""Manoirs de l'agrandissement du Garden District (lot G2) et leurs jardins. Tous inventés : ils reprennent des familles de façades
(italianisante, galeries de fonte, néo-grecque, Queen Anne, arcades de bois, maison haute à double perron), aucune maison réelle.
Appelé par tools/gd_extension.py. Repère d'une maison : avant de la galerie en y = 0, mur de façade en y = G, regard vers -y ;
repère d'un jardin : grille sur le trottoir en y = 0, la maison commence en y = recul. Chaque manoir rend le même plan que gd_export.maison(),
pour que gd_interieur puisse meubler ceux qu'on visite."""
import math
import random

import numpy as np

import gd_abords
import gd_lieux_base as T

# ------------------------------------------------------------------ matières
_t, _u = T.tex, T.uni
ROSE = _t("gd_enduit_vieux_rose", "painted_plaster_wall", (.43, .19, .19), .4)
ROSE_CLAIR = _t("gd_enduit_rose_poudre", "painted_plaster_wall", (.58, .36, .31), .4)
SAUGE = _t("gd_clin_sauge", "white_planks_clean", (.33, .45, .33), .6, .6)
SAUGE_E = _t("gd_enduit_sauge", "painted_plaster_wall", (.36, .46, .34), .4)
IVOIRE_E = _t("gd_enduit_ivoire", "painted_plaster_wall", (.62, .55, .40), .35)
BEURRE = _t("gd_clin_beurre", "white_planks_clean", (.70, .53, .24), .6, .6)
BLEU_PALE = _t("gd_clin_bleu_pale", "white_planks_clean", (.34, .46, .55), .6, .6)
GRIS_PERLE = _t("gd_clin_gris_perle", "white_planks_clean", (.50, .51, .50), .6, .6)
BLANC_E = _t("gd_enduit_blanc_casse", "white_stucco", (.66, .64, .58), .45)
BRIQUE_P = _t("gd_brique_pale", "large_red_bricks", (.40, .22, .15), .75, .8)
BRIQUE_B = _t("gd_brique_blanchie", "large_red_bricks", (.56, .52, .45), .75, .8)
PIERRE_C = _t("gd_pierre_claire", "stone_pavers", (.52, .49, .42), .6)
BARDEAU = _t("gd_bardeau_gris", "roof_slates_03", (.20, .21, .22), .9)
ARD_VERTE = _t("gd_ardoise_verte", "roof_slates_03", (.08, .13, .10), .5)
BOIS_BLANC = _t("gd_boiserie_ivoire", "white_planks_clean", (.72, .68, .56), .8, .45)
FER_BLANC = _u("gd_fer_blanc", (.62, .62, .58), .45, .2)
FONTE_VERTE = _u("gd_fonte_vert_gris", (.075, .14, .115), .45, .55)
FONTE_NOIRE = _u("gd_fonte_noire", (.013, .014, .016), .34, .75)
PLAF_TEAL = _u("gd_plafond_sarcelle", (.07, .29, .28), .5)
PLAF_AZUR = _u("gd_plafond_azur", (.30, .48, .55), .5)
PLAF_ROUGE = _u("gd_plafond_grenat", (.17, .045, .05), .5)
VOLET_SAPIN = _u("gd_volet_sapin", (.012, .045, .030), .38)
VOLET_GRENAT = _u("gd_volet_grenat", (.085, .012, .018), .38)
VOLET_GRIS = _u("gd_volet_ardoise", (.035, .055, .07), .38)
PORTE_NOIRE = _u("gd_porte_noire", (.006, .007, .009), .18)
PORTE_ROUGE = _u("gd_porte_rouge", (.22, .012, .012), .22)
RIDEAU = _u("gd_rideau_ecru", (.55, .48, .36), .85)
STATUE = _u("gd_statue_vert_de_gris", (.20, .33, .29), .55, .35)
CUIVRE_V = _u("gd_cuivre_vieilli", (.12, .25, .20), .5, .5)

LISSE = T.BOISERIE
MASSIFS = (T.FL_ROSE, T.FL_BLANC, T.FL_ROUGE, T.FL_MAUVE, T.FL_BOUG)


def _arc(cx, y, z, rx, rz, a0=0., a1=math.pi, n=20):
    return [(cx + rx * math.cos(a), y, z + rz * math.sin(a)) for a in np.linspace(a0, a1, n + 1)]


def _disque(B, x, y, z, r, mat, n=10, rz=None):
    """Petit disque en façade (regard -y)."""
    T.pan(B, [(x + r * math.cos(a), y, z + (rz or r) * math.sin(a)) for a in np.linspace(0, math.tau, n + 1)[:-1]], mat)


# ------------------------------------------------------------------ fenêtres et portes
def baie(B, V, g, x, y, z, w, h, style="droit", volet=None, trim=None, lum=False, rideau=True):
    """Haute fenêtre à petits bois ; chambranle mouluré, appui sur consoles, couronnement selon le style, persiennes, rideaux."""
    trim = LISSE if trim is None else trim
    T.vitre(V, x - w / 2, x + w / 2, y + .03, z, z + h, T.LUMIERE if lum else T.VITRE)
    for s in (-1, 1):
        cx = x + s * (w / 2 + .08)
        B.boite((cx - .085, y - .09, z - .02), (cx + .085, y + .03, z + h + .02), trim)
        B.boite((cx - .045, y - .115, z + .02), (cx + .045, y - .09, z + h - .02), trim)
    B.boite((x - w / 2 - .22, y - .19, z - .10), (x + w / 2 + .22, y + .03, z), trim)
    B.boite((x - w / 2 - .18, y - .14, z - .16), (x + w / 2 + .18, y + .02, z - .10), trim)
    for s in (-1, 1):
        cx = x + s * (w / 2 + .04)
        B.boite((cx - .04, y - .12, z - .32), (cx + .04, y - .02, z - .16), trim)
    B.poutre((x, y + .012, z), (x, y + .012, z + h), .04, .03, trim)
    for k in (1, 2, 3):
        B.poutre((x - w / 2, y + .012, z + h * k / 4), (x + w / 2, y + .012, z + h * k / 4), .032, .034, trim)
    z1 = z + h
    if style == "cintre":
        r = w / 2
        T.pan(B, [(px, y - .005, pz) for px, _, pz in _arc(x, y, z1, r, r * .72, n=16)], T.LUMIERE if lum else T.VITRE)
        B.tube(_arc(x, y - .06, z1, r + .07, r * .72 + .07), .06, trim, 8)
        B.tube(_arc(x, y - .09, z1, r + .17, r * .72 + .17), .035, trim, 6)
        for a in (math.pi * .25, math.pi * .5, math.pi * .75):
            B.poutre((x, y - .03, z1), (x + r * math.cos(a), y - .03, z1 + r * .72 * math.sin(a)), .03, .025, trim)
        B.boite((x - .08, y - .17, z1 + r * .72 + .02), (x + .08, y - .02, z1 + r * .72 + .30), trim)
        B.boite((x - w / 2 - .2, y - .1, z1 - .02), (x - w / 2 + .02, y + .02, z1 + .06), trim), B.boite((x + w / 2 - .02, y - .1, z1 - .02), (x + w / 2 + .2, y + .02, z1 + .06), trim)
    else:
        B.boite((x - w / 2 - .18, y - .12, z1), (x + w / 2 + .18, y + .03, z1 + .16), trim)
        B.boite((x - w / 2 - .30, y - .22, z1 + .16), (x + w / 2 + .30, y + .01, z1 + .22), trim)
        B.boite((x - w / 2 - .34, y - .25, z1 + .22), (x + w / 2 + .34, y + .01, z1 + .26), trim)
        if style == "fronton":
            a, b, c = (x - w / 2 - .34, y - .2, z1 + .26), (x + w / 2 + .34, y - .2, z1 + .26), (x, y - .2, z1 + .64)
            T.pan(B, [a, b, c], trim)
            B.poutre(a, c, .14, .07, trim), B.poutre(c, b, .14, .07, trim)
        elif style == "capot":
            for s in (-1, 1):
                cx = x + s * (w / 2 + .2)
                B.tube([(cx, y - .02, z1 - .25), (cx, y - .1, z1 - .12), (cx, y - .2, z1 + .06), (cx, y - .21, z1 + .15)], [.03, .045, .055, .05], trim, 6)
    if volet is not None:
        for s in (-1, 1):
            wv = w / 2
            cx = x + s * (w / 2 + .19 + wv / 2)
            B.boite((cx - wv / 2, y - .075, z), (cx - wv / 2 + .06, y - .035, z + h), volet), B.boite((cx + wv / 2 - .06, y - .075, z), (cx + wv / 2, y - .035, z + h), volet)
            for zz in (z, z + h * .46, z + h - .08):
                B.boite((cx - wv / 2, y - .075, zz), (cx + wv / 2, y - .035, zz + .08), volet)
            for zz in np.arange(z + .11, z + h - .09, .068):
                B.poutre((cx - wv / 2 + .055, y - .05, zz), (cx + wv / 2 - .055, y - .05, zz), .052, .011, volet, roulis=.55)
            B.poutre((cx, y - .084, z + .1), (cx, y - .084, z + h - .1), .012, .012, volet)
            for zz in (z + .25, z + h - .3):
                B.boite((cx - s * wv / 2 - .05, y - .09, zz), (cx - s * wv / 2 + .05, y - .035, zz + .05), T.FER)
    if rideau and not lum:
        for s in (-1, 1):                                    # deux pans noués, devant la vitre sombre
            xa, xb = x + s * w / 2, x + s * w * .12
            P = [(xa, z1 - .02), (xb, z1 - .02), (x + s * w * .30, z + h * .62), (x + s * w * .42, z + h * .38), (x + s * w * .36, z + .02), (xa, z + .02)]
            T.pan(B, [(a, y + .018, b) for a, b in (P if s < 0 else P[::-1])], RIDEAU)
            for k in (1, 2):
                B.tube([(x + s * w * (.46 - .11 * k), y + .014, z1 - .04), (x + s * w * (.46 - .045 * k), y + .014, z + h * .42)], .016, RIDEAU, 4)


def porte_close(B, V, x, y, z, w, h, mat, trim):
    """Porte d'entrée fermée à deux vantaux, vitres ovales, imposte et chambranle."""
    T.porte(B, x, y - .02, z, None, w, h, V)
    for s in (-1, 1):
        x0, x1 = sorted((x, x + s * w / 2))
        B.boite((x0 + .005, y - .015, z), (x1 - .005, y + .05, z + h), mat)
        c = (x0 + x1) / 2
        for zb, zt in ((z + .2, z + .85), (z + 1.0, z + h - .2)):
            B.tube([(x0 + .09, y - .03, zb), (x1 - .09, y - .03, zb), (x1 - .09, y - .03, zt), (x0 + .09, y - .03, zt), (x0 + .09, y - .03, zb)], .018, mat, 4)
        rx, rz, cz = (x1 - x0) * .27, h * .21, z + h * .66
        _disque(B, c, y - .02, cz, rx, T.VITRE_D, 16, rz)
        B.tube([(c + rx * math.cos(a), y - .035, cz + rz * math.sin(a)) for a in np.linspace(0, math.tau, 25)], .02, T.LAITON, 5)
        B.tourne(x + s * .09, y - .06, [(z + 1.06, .008), (z + 1.085, .032), (z + 1.12, .034), (z + 1.145, .008)], T.LAITON, 8)


# ------------------------------------------------------------------ corniches, toits
def corniche(B, x0, x1, y0, y1, z, trim, consoles=.75, denticules=True):
    """Entablement de toit : architrave, frise, denticules, consoles par paires, larmier."""
    for e, za, zb in ((.06, -.62, -.54), (.02, -.54, -.30), (.30, -.10, .02), (.36, .02, .08)):
        for a, b in (((x0 - e, y0 - e, z + za), (x1 + e, y0 + .1, z + zb)), ((x0 - e, y1 - .1, z + za), (x1 + e, y1 + e, z + zb)),
                     ((x0 - e, y0, z + za), (x0 + .1, y1, z + zb)), ((x1 - .1, y0, z + za), (x1 + e, y1, z + zb))):
            B.boite(a, b, trim)
    faces = ((x0, x1, lambda u, d: (u, y0 - d)), (y0, y1, lambda u, d: (x0 - d, u)), (y0, y1, lambda u, d: (x1 + d, u)))
    for a, b, P in faces:
        if denticules:
            for u in np.arange(a + .06, b - .03, .17):
                p, q = P(u, .02), P(u + .09, .15)
                B.boite((min(p[0], q[0]), min(p[1], q[1]), z - .20), (max(p[0], q[0]), max(p[1], q[1]), z - .10), trim)
        if consoles:
            n = max(1, int((b - a) / consoles))
            for k in range(n + 1):
                u = a + (b - a) * k / n
                for du in ((-.09, .09) if 0 < k < n else (0.,)):
                    p, q, r = P(u + du, .02), P(u + du, .22), P(u + du, .1)
                    B.tube([(p[0], p[1], z - .56), (r[0], r[1], z - .40), (q[0], q[1], z - .16), (q[0], q[1], z - .10)], [.022, .04, .055, .045], trim, 6)


def parapet(B, x0, x1, y0, y1, z, trim, fronton=False):
    """Parapet à balustres et urnes d'angle."""
    for a, b in (((x0, y0), (x1, y0)), ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)), ((x0, y1), (x1, y1))):
        p, q = np.array(a, float), np.array(b, float)
        d = (q - p) / np.linalg.norm(q - p)
        L = float(np.linalg.norm(q - p))
        for zz, ep in ((z + .06, .12), (z + .66, .10)):
            B.poutre((*p, zz), (*q, zz), .22, ep, trim)
        for u in np.arange(.2, L - .1, .24):
            c = p + d * u
            if int(u / 2.4) != int((u - .24) / 2.4):
                B.boite((c[0] - .14, c[1] - .14, z), (c[0] + .14, c[1] + .14, z + .76), trim)
            else:
                B.tourne(float(c[0]), float(c[1]), [(z + .12, .045), (z + .22, .075), (z + .36, .032), (z + .54, .028), (z + .61, .05)], trim, 8)
    for x in (x0, x1):
        for y in (y0, y1):
            urne(B, x, y, z + .76, trim, .75)
    if fronton:
        w = (x1 - x0) * .17
        T.pan(B, [(-w, y0 - .1, z + .1), (w, y0 - .1, z + .1), (0, y0 - .1, z + 1.35)], trim)
        for a, b in (((-w - .1, z + .1), (0, z + 1.4)), ((0, z + 1.4), (w + .1, z + .1))):
            B.poutre((a[0], y0 - .14, a[1]), (b[0], y0 - .14, b[1]), .2, .12, trim)
        B.tube(_arc(0, y0 - .13, z + .42, .34, .34, 0, math.tau), .045, trim, 6)
        _disque(B, 0, y0 - .12, z + .42, .3, T.VITRE, 16)


def urne(B, x, y, z, mat, e=1.):
    B.tourne(x, y, [(z, .14 * e), (z + .05 * e, .08 * e), (z + .14 * e, .07 * e), (z + .24 * e, .18 * e), (z + .38 * e, .2 * e), (z + .42 * e, .23 * e),
                    (z + .46 * e, .10 * e), (z + .54 * e, .05 * e), (z + .60 * e, .001)], mat, 12)


def croupe(B, x0, x1, y0, y1, z, h, mat, lucarnes=(), trim=None):
    T.toit_croupe(B, x0, x1, y0, y1, z, h, mat, .5)
    for x, style in lucarnes:
        lucarne(B, x, y0 + .7, z + .55, mat, LISSE if trim is None else trim, style)


def lucarne(B, x, y, z, mat, trim, style="pignon"):
    B.boite((x - .6, y, z), (x + .6, y + 1.7, z + 1.35), trim)
    T.vitre(B, x - .34, x + .34, y - .015, z + .22, z + 1.05)
    B.poutre((x, y - .03, z + .22), (x, y - .03, z + 1.05), .03, .02, trim), B.poutre((x - .34, y - .03, z + .65), (x + .34, y - .03, z + .65), .02, .03, trim)
    for s in (-1, 1):
        B.tourne(x + s * .48, y - .05, [(z + .02, .075), (z + .15, .05), (z + 1.08, .042), (z + 1.2, .07)], trim, 8)
    if style == "cintre":
        T.pan(B, [(px, y - .02, pz) for px, _, pz in _arc(x, y, z + 1.05, .34, .26, n=10)], T.VITRE)
        B.tube(_arc(x, y - .06, z + 1.05, .4, .32), .05, trim, 6)
        A = _arc(x, 0, z + 1.3, .74, .42, 0, math.pi, 8)
        for (a, _, b), (c, _, d) in zip(A, A[1:]):
            T.pan(B, [(a, y - .14, b), (a, y + 1.9, b), (c, y + 1.9, d), (c, y - .14, d)], mat)
        T.pan(B, [(px, y - .02, pz) for px, _, pz in _arc(x, 0, z + 1.3, .7, .38, n=10)], trim)
    else:
        T.pan(B, [(x - .8, y - .2, z + 1.28), (x, y - .2, z + 1.98), (x, y + 1.9, z + 1.98), (x - .8, y + 1.9, z + 1.28)], mat)
        T.pan(B, [(x, y - .2, z + 1.98), (x + .8, y - .2, z + 1.28), (x + .8, y + 1.9, z + 1.28), (x, y + 1.9, z + 1.98)], mat)
        T.pan(B, [(x - .62, y - .01, z + 1.35), (x + .62, y - .01, z + 1.35), (x, y - .01, z + 1.9)], trim)
        for a, b in (((x - .76, z + 1.27), (x, z + 1.94)), ((x, z + 1.94), (x + .76, z + 1.27))):
            B.poutre((a[0], y - .14, a[1]), (b[0], y - .14, b[1]), .1, .08, trim)
        B.tourne(x, y - .14, [(z + 1.9, .03), (z + 2.05, .055), (z + 2.3, .004)], trim, 8)


def belvedere(B, V, g, x, y, z, mur, trim, toit):
    """Lanterneau italien : trois fenêtres cintrées, consoles et toit plat à croupe."""
    T.monde(B, (x - 2.0, y, z), (x + 2.0, y + 3.4, z + 2.5), mur)
    for u in (-1.25, 0, 1.25):
        baie(B, V, g, x + u, y - .015, z + .7, .72, 1.15 + (.2 if u == 0 else 0), "cintre", trim=trim, rideau=False, lum=u == 0 and g.random() < 0.)
    for s in (-1, 1):
        B.boite((x + s * 2.0 - .1, y - .06, z), (x + s * 2.0 + .1, y + .05, z + 2.5), trim)
    corniche(B, x - 2.05, x + 2.05, y - .02, y + 3.45, z + 3.0, trim, .65, False)
    T.toit_croupe(B, x - 2.05, x + 2.05, y - .02, y + 3.45, z + 3.08, .9, toit, .35)
    for u in (-1.3, 1.3):
        urne(B, x + u, y + 1.7, z + 3.95, T.FER, .7)


# ------------------------------------------------------------------ colonnes et galeries
def colonne(B, x, y, z0, z1, r, mat, chapiteau="ionique"):
    """Colonne cannelée : plinthe, tore, fût galbé, chapiteau et tailloir."""
    H = z1 - z0
    B.boite((x - r * 1.45, y - r * 1.45, z0), (x + r * 1.45, y + r * 1.45, z0 + r * .7), mat)
    B.tourne(x, y, [(z0 + r * .7, r * 1.32), (z0 + r * .95, r * 1.38), (z0 + r * 1.15, r * 1.12), (z0 + r * 1.35, r * 1.18), (z0 + r * 1.55, r * .98)], mat, 24)
    hc = r * {"ionique": 1.5, "corinthien": 2.6, "dorique": 1.0}[chapiteau]
    za, zb = z0 + r * 1.55, z1 - hc
    B.tourne(x, y, [(za, r * .96), (za + (zb - za) * .33, r * .99), (za + (zb - za) * .66, r * .93), (zb, r * .82)], mat, 24)
    for k in range(16):                                      # arêtes entre les cannelures
        a = k * math.tau / 16
        B.tube([(x + q * math.cos(a), y + q * math.sin(a), z) for q, z in ((r * .975, za + .06), (r * 1.0, za + (zb - za) * .33), (r * .945, za + (zb - za) * .66), (r * .835, zb - .06))], r * .075, mat, 4)
    B.tourne(x, y, [(zb, r * .9), (zb + r * .12, r * 1.0), (zb + r * .24, r * .86)], mat, 24)
    zt = z1 - r * .34
    if chapiteau == "ionique":
        B.tourne(x, y, [(zb + r * .24, r * .9), (zt, r * 1.14)], mat, 20)
        B.boite((x - r * 1.25, y - r * .9, zt - r * .42), (x + r * 1.25, y + r * .9, zt), mat)
        for s in (-1, 1):
            for yy in (y - r * .98, y + r * .98):
                cx, cz = x + s * r * 1.12, zt - r * .55
                B.tube([(cx + s * q * r * math.cos(t), yy, cz + q * r * math.sin(t)) for t, q in ((t, .5 * (1 - t / 11.5)) for t in np.linspace(math.pi / 2, -2.6 * math.pi, 26))], r * .085, mat, 4)
    elif chapiteau == "corinthien":
        B.tourne(x, y, [(zb + r * .24, r * .84), (zb + r * 1.6, r * .98), (zt, r * 1.3)], mat, 20)
        for rang, (zf, hf, n) in enumerate(((zb + r * .25, r * 1.05, 10), (zb + r * .95, r * 1.25, 10))):
            for k in range(n):
                a = (k + .5 * rang) * math.tau / n
                c, s = math.cos(a), math.sin(a)
                P = [(r * .9, 0), (r * 1.0, hf * .55), (r * 1.2, hf * .95), (r * 1.34, hf * .82)]
                for (d0, h0), (d1, h1), l0, l1 in zip(P, P[1:], (.27, .24, .16), (.24, .16, .02)):
                    q = [(x + d * c - u * r * s, y + d * s + u * r * c, zf + h) for d, h, u in ((d0, h0, -l0), (d0, h0, l0), (d1, h1, l1), (d1, h1, -l1))]
                    T.pan(B, q, mat)
    else:
        B.tourne(x, y, [(zb + r * .24, r * .86), (zt, r * 1.22)], mat, 24)
    B.boite((x - r * 1.42, y - r * 1.42, zt), (x + r * 1.42, y + r * 1.42, z1), mat)


def pilier_fonte(B, x, y, z0, z1, mat, double=True):
    """Colonnettes de fonte jumelées reliées par des anneaux, bases et chapiteaux."""
    for u in ((-.085, .085) if double else (0.,)):
        B.tourne(x + u, y, [(z0, .06), (z0 + .12, .045), (z0 + .5, .048), (z0 + .58, .03), (z1 - .25, .028), (z1 - .16, .048), (z1, .055)], mat, 8)
    if double:
        for z in np.arange(z0 + .75, z1 - .3, .27):
            T.anneau(B, (x, y, z), .06, mat, .009, 10)


def arche_fonte(B, a, b, y, z, mat, H=.95):
    """Arc de dentelle de fonte d'un poteau à l'autre, sous la poutre en z : double arc, rosaces dans les écoinçons, volutes et pendentif."""
    m, r = (a + b) / 2, (b - a) / 2 - .06
    for dr, dz, ep in ((0., 0., .022), (.085, .085, .012)):
        B.tube(_arc(m, y, z - H - .02, r - dr, H - .14 - dz, n=28), ep, mat, 5)
    B.tube([(a + .05, y, z - .03), (b - .05, y, z - .03)], .016, mat, 4)
    for t in np.linspace(.0, math.pi, 25):
        p = (m + (r - .04) * math.cos(t), z - H - .02 + (H - .19) * math.sin(t))
        B.tube([(p[0], y, p[1]), (m + (r - .085) * math.cos(t), y, z - H - .02 + (H - .24) * math.sin(t))], .008, mat, 4)
    for s in (-1, 1):
        for u, v, rr in ((.86, .28, .12), (.66, .17, .085), (.47, .12, .06), (.93, .58, .075), (.76, .42, .055)):
            T.anneau(B, (m + s * r * u, y, z - H * v), rr * min(1., r), mat, .008, 12)
            T.anneau(B, (m + s * r * u, y, z - H * v), rr * min(1., r) * .4, mat, .006, 8)
        t = np.linspace(0, 1.7 * math.pi, 16)
        cx = m + s * r * .72
        B.tube([(cx + s * .16 * (1 - q / 7) * math.cos(q), y, z - H * .30 + .16 * (1 - q / 7) * math.sin(q)) for q in t], .007, mat, 4)
    B.tube([(m, y, z - .14), (m, y, z - .26)], .012, mat, 4)
    T.anneau(B, (m, y, z - .31), .055, mat, .009, 10)


def frise_fonte(B, a, b, y, z, mat):
    """Lambrequin sous la rive d'un toit ou d'un plancher."""
    B.tube([(a, y, z), (b, y, z)], .012, mat, 4), B.tube([(a, y, z - .2), (b, y, z - .2)], .008, mat, 4)
    n = max(1, int((b - a) / .2))
    for k in range(n):
        x = a + (b - a) * (k + .5) / n
        T.anneau(B, (x, y, z - .1), .075, mat, .007, 10)
        B.tube([(x - .06, y, z - .2), (x, y, z - .31), (x + .06, y, z - .2)], .006, mat, 4)


def arche_bois(B, a, b, y, z, trim, H=.85):
    """Arc surbaissé de bois découpé entre deux poteaux : intrados, écoinçons à jours, clef pendante."""
    m, r = (a + b) / 2, (b - a) / 2 - .09
    A = _arc(m, y, z - H, r, H - .12, n=18)
    for p, q in zip(A, A[1:]):
        B.poutre(p, q, .07, .09, trim)
    B.boite((a + .05, y - .05, z - .1), (b - .05, y + .05, z), trim)
    for p in A[2:-2:2]:
        B.poutre((p[0], y, p[2] + .03), (p[0], y, z - .08), .028, .028, trim)
    for s in (-1, 1):
        T.anneau(B, (m + s * r * .76, y, z - H * .34), .12, trim, .022, 12)
        T.anneau(B, (m + s * r * .9, y, z - H * .62), .065, trim, .016, 10)
    B.tourne(m, y, [(z - .42, .004), (z - .34, .055), (z - .24, .028), (z - .12, .06)], trim, 8)


def plancher_galerie(B, x0, x1, y0, z, trim, plafond=None, dessous=False):
    T.monde(B, (x0 - .1, -.05, z - .14), (x1 + .1, y0, z), T.PLANCHER)
    B.boite((x0 - .16, -.13, z - .34), (x1 + .16, .03, z - .02), trim)
    B.boite((x0 - .19, -.17, z - .08), (x1 + .19, .03, z - .02), trim)
    if dessous:
        B.boite((x0, .03, z - .36), (x1, y0, z - .33), plafond)
        for x in np.arange(x0 + .5, x1 - .2, .55):
            B.boite((x - .02, .03, z - .39), (x + .02, y0, z - .36), plafond)


def fougere(B, g, x, y, z):
    B.tube([(x, y, z + .55), (x, y, z + .12)], .006, T.FER, 3)
    B.tourne(x, y, [(z - .06, .09), (z + .12, .17)], T.TERRE, 10)
    for k in range(9):
        T.palme(B, g, (x, y, z + .1), k * .7 + g.random(), .5, .14, T.FOUGERE, 8)


# ------------------------------------------------------------------ la maison
def manoir(nom, S, seed):
    """Maison d'un des styles « dentelle », « italien », « colossal », « rotonde », « arcades », « perron ». Rend le plan (voir gd_export.maison)."""
    g, B, V, K = random.Random(seed), T.Bois(), T.Bois(), []
    st = S["style"]
    W, D, G = S["W"], S["D"], S["G"]
    Z0, H1, H2 = S.get("Z0", 1.15), S.get("H1", 4.2), S.get("H2", 3.9)
    Z1, Z2 = Z0 + H1, Z0 + H1 + H2
    mur, trim, volet, toit, plaf = S["mur"], S.get("trim", LISSE), S["volet"], S.get("toit", T.ARDOISE), S.get("plafond", PLAF_AZUR)
    fer = S.get("fer", FONTE_VERTE)
    ouvert = S.get("visite", False)
    x0, x1, y0, y1 = -W / 2, W / 2, G, G + D
    n = S.get("n", 5)
    X = [float(v) for v in np.linspace(x0 + 1.4, x1 - 1.4, n)]
    ip = S.get("ip", n // 2)
    px = mx = X[ip]
    hauteurs = (2.85, 2.55)
    style_bas, style_haut = S.get("baies", ("droit", "droit"))
    perron = st == "perron"

    # ---- soubassement et escalier
    if perron:
        T.monde(B, (x0, 0, 0), (x1, y1, Z0 - .12), T.BRIQUE)
        for x in np.arange(x0 + 1.0, x1 - .7, 1.7):
            B.tube(_arc(x, -.02, .55, .48, .5), .09, T.BRIQUE, 6)
            _disque(B, x, -.008, .55, .42, T.NOIR_MAT, 14, .45)
            B.boite((x - .42, -.012, .02), (x + .42, .0, .55), T.NOIR_MAT)
            for k in range(-4, 5):
                B.tube([(x + k * .095, -.03, .02), (x + k * .095, -.03, .9)], .008, T.FER, 4)
    else:
        T.soubassement(B, x0, x1, 0, y1, Z0, mx, 2.4)

    # ---- murs percés et baies
    avant = [(px, 1.45, Z0 - .2, Z0 + 3.45)]
    for etage, (z, h) in enumerate(zip((Z0, Z1), hauteurs)):
        for i, x in enumerate(X):
            if etage == 0 and i == ip:
                if ouvert:
                    T.porte(B, x, y0 - .02, z, volet, 1.35, 2.9, V)
                else:
                    porte_close(B, V, x, y0 - .02, z, 1.35, 2.9, S.get("porte", PORTE_NOIRE), trim)
                continue
            zb = z + (.3 if etage == 0 else .45)
            baie(B, V, g, x, y0 - .02, zb, 1.08, h, style_bas if etage == 0 else style_haut, volet, trim, g.random() < 0., not ouvert)       # pas de fenêtre allumée en plein jour : un aplat orange
            avant.append((x, 1.08, zb, zb + h))
    T.G["mur"](B, 0, y0, .18, x0, x1, Z0 - .12, Z2, mur, avant)
    nc = max(2, int((D - 2) / 3.2))
    cote = [(float(y), 1.1, z, z + 2.25) for z in (Z0 + .55, Z1 + .5) for y in np.linspace(y0 + 1.8, y1 - 1.8, nc)]
    arriere = [(x, 1.08, z, z + 2.25) for z in (Z0 + .55, Z1 + .5) for x in X]
    T.G["mur"](B, 0, y1 - .18, .18, x0, x1, Z0 - .12, Z2, mur, arriere)
    T.G["mur"](B, 1, x0, .18, y0 + .18, y1 - .18, Z0 - .12, Z2, mur, cote)
    T.G["mur"](B, 1, x1 - .18, .18, y0 + .18, y1 - .18, Z0 - .12, Z2, mur, cote)
    for s, xx in ((-1, x0), (1, x1)):                        # fenêtres des côtés, avec persiennes
        for y, w, z, zt in cote:
            T.vitre_y(V, xx - s * .09, y - w / 2, y + w / 2, z, zt)
            B.boite((xx - .11, y - .72, zt), (xx + .11, y + .72, zt + .14), trim), B.boite((xx - .15, y - .78, zt + .14), (xx + .15, y + .78, zt + .2), trim)
            B.boite((xx - .12, y - .7, z - .11), (xx + .12, y + .7, z), trim)
            for k in (-1, 0, 1):
                B.poutre((xx - s * .05, y + k * .55, z), (xx - s * .05, y + k * .55, zt), .05, .05, trim)
            for q in (.33, .66):
                B.poutre((xx - s * .05, y - .55, z + (zt - z) * q), (xx - s * .05, y + .55, z + (zt - z) * q), .04, .045, trim)
            for k in (-1, 1):
                yv = y + k * .86
                for yy in (yv - .24, yv + .2):
                    B.boite((xx + s * .01 - .025, yy, z), (xx + s * .01 + .025, yy + .05, zt), volet)
                for zz in np.arange(z + .05, zt - .03, .085):
                    B.poutre((xx + s * .025, yv - .2, zz), (xx + s * .025, yv + .2, zz), .012, .06, volet)
    for x, w, z, zt in arriere:
        T.vitre(V, x - w / 2, x + w / 2, y1 - .09, z, zt)
        B.boite((x - w / 2 - .1, y1 - .02, z - .08), (x + w / 2 + .1, y1 + .08, z), trim), B.boite((x - w / 2 - .1, y1 - .02, zt), (x + w / 2 + .1, y1 + .08, zt + .12), trim)
        B.poutre((x, y1 - .05, z), (x, y1 - .05, zt), .04, .04, trim), B.poutre((x - w / 2, y1 - .05, (z + zt) / 2), (x + w / 2, y1 - .05, (z + zt) / 2), .04, .04, trim)
    if S.get("clins"):                                       # bardage à clin en relief
        for z in np.arange(Z0 + .1, Z2 - .5, .17):
            for u, v, zb, zt in T.troue(x0, x1, z - .075, z + .075, avant):
                B.poutre((u, y0 - .014, (zb + zt) / 2), (v, y0 - .014, (zb + zt) / 2), .022, max(.02, zt - zb), mur, roulis=.07)
            for s, xx in ((-1, x0), (1, x1)):
                for u, v, zb, zt in T.troue(y0, y1, z - .075, z + .075, [(c, w + .1, a, b) for c, w, a, b in cote]):
                    B.poutre((xx + s * .014, u, (zb + zt) / 2), (xx + s * .014, v, (zb + zt) / 2), .022, max(.02, zt - zb), mur, roulis=.07 * s)
    for s, xx in ((-1, x0), (1, x1)):                        # chaînes d'angle ou pilastres, descentes d'eau
        if S.get("chaines", True):
            for k, z in enumerate(np.arange(Z0, Z2 - .9, .34)):
                L = .52 if k % 2 else .32
                B.boite((min(xx + s * .035, xx - s * L), y0 - .035, z + .02), (max(xx + s * .035, xx - s * L), y0, z + .31), trim)
                B.boite((xx - .035 + s * .02, y0 - .035, z + .02), (xx + .035 + s * .02, y0 + (.32 if k % 2 else .52), z + .31), trim)
        B.tube([(xx + s * .09, y1 - .3, Z2 - .5), (xx + s * .09, y1 - .3, .35), (xx + s * .35, y1 - .3, .08)], .055, T.FER_VERT, 8)
    B.boite((x0 - .04, y0 - .05, Z1 - .06), (x1 + .04, y0, Z1 + .08), trim)

    # ---- collisions de la coque, des galeries et de l'escalier
    T.G["mur"](None, 0, y0, .18, x0, x1, 0, Z2, None, [(px, 1.35, Z0 - .02, Z0 + 2.95)] if ouvert else [], K)
    T.coll((x0, y1 - .18, 0), (x1, y1, Z2), K), T.coll((x0, y0, 0), (x0 + .18, y1, Z2), K), T.coll((x1 - .18, y0, 0), (x1, y1, Z2), K)
    if not perron:
        for a, b in ((x0, mx - 1.2), (mx + 1.2, x1)):
            T.coll((a, -.02, 0), (b, .14, Z0 + .95), K)
        ny = max(3, int(Z0 / .17))
        T.rampe(mx - 1.2, mx + 1.2, -.32 * ny - .2, 0, 0, Z0, K)
        for s in (-1, 1):
            T.coll((mx + s * 1.26 - .05, -.32 * ny, 0), (mx + s * 1.26 + .05, 0, Z0 + .9), K)
    else:
        perron_double(dict(B=B, K=K), mx, W, Z0)
    T.coll((x0 - .1, -.02, 0), (x1 + .1, y0 + .2, Z0), K)
    T.coll((x0 - .1, 0, 0), (x0, y0, Z0 + .95), K), T.coll((x1, 0, 0), (x1 + .1, y0, Z0 + .95), K)

    # ---- galeries
    P = [float(v) for v in np.linspace(x0 + .12, x1 - .12, n + 1)]
    lampes = []
    if st in ("dentelle", "arcades", "rotonde"):
        for et, (z, zt) in enumerate(((Z0, Z1), (Z1, Z2))):
            plancher_galerie(B, x0, x1, y0, z, trim, plaf, et == 1)
            sous = zt - .36 if et == 0 else zt - .26
            for i, x in enumerate(P):
                if st == "dentelle":
                    pilier_fonte(B, x, .08, z, sous, fer, 0 < i < n or n < 4)
                else:
                    B.boite((x - .09, -.01, z), (x + .09, .17, z + .95), trim)
                    B.tourne(x, .08, [(z + .95, .08), (z + 1.05, .05), (z + 1.5, .085), (sous - 1.0, .06), (sous - .9, .09), (sous - .8, .06)], trim, 12)
                    B.boite((x - .075, .005, sous - .8), (x + .075, .155, sous), trim)
                    B.boite((x - .1, -.02, sous - .88), (x + .1, .18, sous - .8), trim)
            for a, b in zip(P[:-1], P[1:]):
                if st == "dentelle":
                    arche_fonte(B, a, b, .08, sous, fer, min(1.05, (b - a) * .42))
                else:
                    arche_bois(B, a, b, .08, sous, trim, min(.9, (b - a) * .36))
                if not (et == 0 and a < mx < b):
                    if st == "arcades":
                        T.balustres(B, a + .1, b - .1, .08, z)
                    else:
                        T.garde_fer(B, a + .08, b - .08, .08, z, fer)
        B.boite((x0, .02, Z2 - .26), (x1, y0, Z2 - .22), plaf)
        for x in np.arange(x0 + .5, x1 - .2, .55):
            B.boite((x - .02, .02, Z2 - .29), (x + .02, y0, Z2 - .26), plaf)
        for s, xx in ((-1, x0 - .04), (1, x1 + .04)):        # retours des galeries sur les côtés
            for z, zt in ((Z0, Z1 - .36), (Z1, Z2 - .26)):
                if st == "arcades":
                    B.poutre((xx, .08, z + .88), (xx, y0, z + .88), .08, .07, trim)
                    for y in np.arange(.2, y0, .17):
                        B.tourne(xx, float(y), [(z + .02, .03), (z + .2, .045), (z + .6, .022), (z + .85, .032)], trim, 6)
                else:
                    B.poutre((xx, .05, z + .95), (xx, y0, z + .95), .05, .045, fer), B.poutre((xx, .05, z + .1), (xx, y0, z + .1), .04, .03, fer)
                    for y in np.arange(.2, y0, .13):
                        B.tube([(xx, y, z + .1), (xx, y, z + .95)], .008, fer, 4)
                    for y in np.arange(.45, y0 - .2, .5):
                        B.tube([(xx, y + .19 * math.cos(a), z + .52 + .19 * math.sin(a)) for a in np.linspace(0, math.tau, 17)], .007, fer, 4)
                    B.tube([(xx, .08, zt), (xx, y0, zt)], .012, fer, 4)
                    for y in np.arange(.2, y0 - .1, .22):
                        B.tube([(xx, y + .09 * math.cos(a), zt - .11 + .09 * math.sin(a)) for a in np.linspace(0, math.tau, 11)], .007, fer, 4)
    elif st in ("colossal", "perron"):
        r = .24 if st == "colossal" else .17
        for z, et in ((Z0, 0), (Z1, 1)):
            plancher_galerie(B, x0, x1, y0, z, trim, plaf, et == 1)
        for x in P:
            colonne(B, x, .16, Z0, Z2 - .55, r, trim, S.get("chapiteau", "ionique"))
        for a, b in zip(P[:-1], P[1:]):
            T.garde_fer(B, a + r + .06, b - r - .06, .16, Z1, fer)
            if st == "perron" and not a < mx < b:
                T.balustres(B, a + r + .05, b - r - .05, .16, Z0)
        B.boite((x0, .34, Z2 - .28), (x1, y0, Z2 - .24), plaf)
        for s, xx in ((-1, x0 - .04), (1, x1 + .04)):
            for z in (Z0, Z1):
                B.poutre((xx, .1, z + .92), (xx, y0, z + .92), .08, .06, trim)
                for y in np.arange(.4, y0 - .05, .16):
                    B.tourne(xx, float(y), [(z + .02, .03), (z + .2, .045), (z + .6, .022), (z + .89, .032)], trim, 6)
        B.boite((x0 - .14, -.16, Z2 - .55), (x1 + .14, .36, Z2 - .28), trim)
        B.boite((x0 - .2, -.24, Z2 - .28), (x1 + .2, .36, Z2 - .2), trim)
        for x in np.arange(x0 + .1, x1, .2):
            B.boite((x - .05, -.22, Z2 - .36), (x + .05, -.16, Z2 - .28), trim)
    else:                                                    # italien : portique d'un niveau, fenêtres cintrées nues à l'étage
        plancher_galerie(B, x0, x1, y0, Z0, trim)
        for x in P:
            for u in ((-.2, .2) if 0 < P.index(x) < n else (0.,)):
                colonne(B, x + u, .2, Z0, Z1 - .58, .125, trim, "corinthien")
        for a, b in zip(P[:-1], P[1:]):
            arche_bois(B, a + .12, b - .12, .2, Z1 - .58, trim, .62)
            if not a < mx < b:
                T.balustres(B, a + .3, b - .3, .2, Z0)
            T.balustres(B, a + .15, b - .15, .12, Z1 + .1, .7)
            B.boite((b - .12, -.02, Z1 + .08), (b + .12, .24, Z1 + .92), trim)
            urne(B, b, .11, Z1 + .92, trim, .7)
        B.boite((P[0] - .12, -.02, Z1 + .08), (P[0] + .12, .24, Z1 + .92), trim), urne(B, P[0], .11, Z1 + .92, trim, .7)
        B.boite((x0 - .1, -.1, Z1 - .58), (x1 + .1, .42, Z1 - .24), trim)
        T.monde(B, (x0 - .2, -.25, Z1 - .04), (x1 + .2, y0, Z1 + .1), trim)
        B.boite((x0 - .14, -.18, Z1 - .24), (x1 + .14, .42, Z1 - .04), trim)
        B.boite((x0, .42, Z1 - .2), (x1, y0, Z1 - .16), plaf)
        for x in np.arange(x0 + .25, x1, .45):
            for u in (-.06, .06):
                B.boite((x + u - .03, -.22, Z1 - .2), (x + u + .03, -.14, Z1 - .04), trim)
    if st == "rotonde":
        rotonde(B, g, V, x1, y0, Z0, Z1, Z2, trim, fer, plaf, toit, K)
    # lanternes et fougères sous les galeries
    for z in ((Z1 - .9,) if st == "italien" else (Z1 - 1.25, Z2 - 1.1)):
        for i, (a, b) in enumerate(zip(P[:-1], P[1:])):
            if (i + (z > Z1)) % 2 == 0 and g.random() < .8:
                fougere(B, g, (a + b) / 2, .35, z - .15)
    for x in (px - 1.0, px + 1.0):                          # deux lanternes à gaz de part et d'autre de la porte
        T.lanterne_mur(B, x, y0 - .12, Z0 + 2.2)
    lampes.append((px, max(.9, y0 - 1.0), Z0 + 3.1, 18.))

    # ---- couronnement
    toit_style = S.get("couronne", "croupe")
    corniche(B, x0, x1, y0 if st != "colossal" else .0, y1, Z2 + .34, trim, S.get("consoles", .75))
    if toit_style == "parapet":
        T.monde(B, (x0, y0 if st != "colossal" else 0, Z2 + .34), (x1, y1, Z2 + .46), BARDEAU)
        parapet(B, x0, x1, (y0 if st != "colossal" else 0) - .05, y1, Z2 + .46, trim, S.get("fronton", False))
    elif toit_style == "belvedere":
        T.toit_croupe(B, x0, x1, y0, y1, Z2 + .42, 1.6, toit, .45)
        belvedere(B, V, g, px, y0 + 1.1, Z2 + .42, mur, trim, toit)
    elif toit_style == "pignons":
        croupe(B, x0, x1, y0 + .3, y1, Z2 + .42, 2.6, toit)
        for cx, lw in ((x0 + 2.6, 2.3), (x1 - 3.4, 1.9)):
            pignon_rue(B, V, g, cx, y0 - .12, Z2 + .42, lw, lw * 1.25, toit, mur, trim)
    else:
        lu = [(float(v), S.get("lucarne", "pignon")) for v in (np.linspace(-W * .27, W * .27, 3))]
        croupe(B, x0, x1, y0 if st != "colossal" else .0, y1, Z2 + .42, 3.0, toit, lu, trim)
    for x, y in ((x0 + 1.3, y0 + D * .65), (x1 - 1.3, y0 + D * .4)):
        T.cheminee(B, x, y, Z2 + .3, Z2 + 4.1)

    T.ecrit(nom, B)
    nomv = nom.replace("manoir", "vitrage")
    if ouvert:
        T.vitres(nomv, V)
    else:
        T.ecrit(nomv, V)
    return dict(W=W, D=D, G=G, Z0=Z0, Z1=Z1, Z2=Z2, px=px, mx=mx, porte=dict(p=[px - .675, y0 + .09, Z0], w=1.35, maille="gd_porte"), style=st, seed=seed, boites=K,
                avant=avant, cote=cote, arriere=arriere, X=X, lampes=lampes, vitrage=nomv + ("__verre" if ouvert else ""), ouvert=ouvert,
                fauteuils=[X[0] if ip else X[1], X[-1] if ip != n - 1 else X[-2]], toit=Z2)


def pignon_rue(B, V, g, cx, y, z, lw, h, toit, mur, trim):
    """Pignon sur rue à bardeaux en écailles, fenêtre cintrée, rives découpées et épi."""
    T.pan(B, [(cx - lw, y, z), (cx + lw, y, z), (cx, y, z + h)], mur)
    for k in range(1, int(h / .2)):                          # écailles
        zz = z + k * .2
        demi = lw * (1 - (zz - z) / h) - .08
        for x in np.arange(cx - demi + (k % 2) * .09, cx + demi, .18):
            if not (abs(x - cx) < .6 and .35 * h - .5 < zz - z < .35 * h + .55):
                T.pan(B, [(x + .085 * math.cos(a), y - .02 - .004 * (k % 3), zz + .11 * math.sin(a)) for a in np.linspace(math.pi, math.tau, 6)], mur)
    baie(B, V, g, cx, y - .02, z + h * .35 - .42, .78, .72, "cintre", trim=trim, rideau=False)
    for s in (-1, 1):
        a = cx + s * (lw + .4)
        zb = z - .4 * h / lw
        P = [(a, y - .45, zb), (cx, y - .45, z + h), (cx, y + 3.0, z + h), (a, y + 3.0, zb)]
        T.pan(B, P[::-s], toit)
        T.pan(B, [(p[0], p[1], p[2] - .08) for p in P][::s], trim)
        A, C = np.array((a, y - .47, zb)), np.array((cx, y - .47, z + h))
        B.poutre(A, C, .1, .2, trim)
        for k in range(1, int(np.linalg.norm(C - A) / .26)):
            p = A + (C - A) * k * .26 / np.linalg.norm(C - A)
            T.anneau(B, (p[0], p[1], p[2] - .2), .085, trim, .02, 8)
    B.tourne(cx, y - .45, [(z + h - .5, .004), (z + h - .4, .07), (z + h - .2, .04), (z + h + .15, .075), (z + h + .9, .004)], trim, 8)


def rotonde(B, g, V, x1, y0, Z0, Z1, Z2, trim, fer, plaf, toit, K):
    """Galerie ronde à l'angle droit, sur deux niveaux, coiffée d'un cône à écailles."""
    cx, cy, R = x1 - .5, y0, 3.1
    A = np.linspace(math.pi, 2.5 * math.pi, 9)
    P = lambda a, r, z: (cx + r * math.cos(a), cy + r * math.sin(a), z)
    fin = np.linspace(math.pi, 2.5 * math.pi, 37)
    T.pan(B, [P(a, R + .1, Z0) for a in fin] + [(cx, cy, Z0)], T.PLANCHER)
    for a, b in zip(fin[:-1], fin[1:]):
        T.pan(B, [P(a, R, 0), P(b, R, 0), P(b, R, Z0 - .14), P(a, R, Z0 - .14)], T.BRIQUE)
        for z in (Z0, Z1):
            B.poutre(P(a, R + .06, z - .16), P(b, R + .06, z - .16), .14, .3, trim)
        B.poutre(P(a, R + .06, Z2 - .3), P(b, R + .06, Z2 - .3), .16, .4, trim)
        B.poutre(P(a, R + .22, Z2 - .08), P(b, R + .22, Z2 - .08), .22, .12, trim)
    T.pan(B, [P(a, R, Z1) for a in fin] + [(cx, cy, Z1)], T.PLANCHER)
    T.pan(B, ([P(a, R, Z1 - .33) for a in fin] + [(cx, cy, Z1 - .33)])[::-1], plaf)
    T.pan(B, ([P(a, R, Z2 - .46) for a in fin] + [(cx, cy, Z2 - .46)])[::-1], plaf)
    for z, zt in ((Z0, Z1 - .34), (Z1, Z2 - .48)):
        for a in A:
            x, y, _ = P(a, R - .05, 0)
            B.boite((x - .08, y - .08, z), (x + .08, y + .08, z + .9), trim)
            B.tourne(x, y, [(z + .9, .075), (z + 1.0, .048), (z + 1.45, .08), (zt - .7, .055), (zt - .6, .085), (zt - .5, .055), (zt, .06)], trim, 10)
        for a, b in zip(A[:-1], A[1:]):
            p, q = np.array(P(a, R - .05, 0)), np.array(P(b, R - .05, 0))
            # arc surbaissé et balustres, le long de la corde
            m = (p + q) / 2
            for k in range(10):
                t0, t1 = k / 10, (k + 1) / 10
                h0, h1 = .55 * math.sin(math.pi * t0), .55 * math.sin(math.pi * t1)
                u, v = p + (q - p) * t0, p + (q - p) * t1
                B.poutre((u[0], u[1], zt - .65 + h0), (v[0], v[1], zt - .65 + h1), .06, .08, trim)
                if k:
                    B.poutre((u[0], u[1], zt - .62 + h0), (u[0], u[1], zt), .025, .025, trim)
            B.tourne(float(m[0]), float(m[1]), [(zt - .34, .004), (zt - .26, .05), (zt - .1, .04)], trim, 6)
            for zz, ep in ((.1, .06), (.86, .08)):
                B.poutre((p[0], p[1], z + zz), (q[0], q[1], z + zz), ep, ep * .8, trim)
            for k in range(1, int(np.linalg.norm(q - p) / .15)):
                u = p + (q - p) * k * .15 / np.linalg.norm(q - p)
                B.tourne(float(u[0]), float(u[1]), [(z + .12, .028), (z + .28, .046), (z + .55, .02), (z + .83, .03)], trim, 6)
    sommet = (cx, cy, Z2 + 3.4)
    for a, b in zip(fin[:-1:2], fin[2::2]):
        T.pan(B, [P(a, R + .42, Z2 - .04), P(b, R + .42, Z2 - .04), sommet], toit)
    B.tube([(cx, cy, Z2 + 3.3), (cx, cy, Z2 + 4.4)], .03, T.FER, 6)
    B.tourne(cx, cy, [(Z2 + 3.25, .12), (Z2 + 3.45, .06), (Z2 + 3.65, .1), (Z2 + 3.8, .004)], CUIVRE_V, 10)
    for k in range(10):                                      # collisions de la galerie ronde
        a = math.pi + (k + .5) * 1.5 * math.pi / 10
        x, y, _ = P(a, R - .1, 0)
        K.append([x, y, (Z0 + .9) / 2, .05, R * .75 * math.pi / 10 * 1.2, (Z0 + .9) / 2, a, 0.])
    T.coll((cx - 2.2, cy - 2.2, 0), (cx + 2.2, cy, Z0), K)


def perron_double(M, mx, W, Z0):
    """Deux volées qui montent l'une vers l'autre jusqu'au palier devant la porte (maison haute). Repère de la maison."""
    B, K = M["B"], M["K"]
    n = int(round(Z0 / .17))
    giron = .27
    L = n * giron
    for s in (-1, 1):
        xa, xb = mx + s * (1.0 + L), mx + s * 1.0
        for k in range(n):
            u0, u1 = sorted((xa + (xb - xa) * k / n, xb))
            T.monde(B, (u0, -1.45, Z0 * k / n), (u1, -.12, Z0 * (k + 1) / n), PIERRE_C)
        for y in (-1.45, -.16):
            B.poutre((xa, y, .95), (xb, y, Z0 + .95), .09, .07, T.FER)
            for k in range(0, n + 1):
                x = xa + (xb - xa) * k / n
                B.tube([(x, y, Z0 * k / n), (x, y, Z0 * k / n + .95)], .011, T.FER, 4)
                if k < n:
                    T.anneau(B, (x + (xb - xa) / n / 2, y, Z0 * (k + .5) / n + .5), .09, T.FER, .006, 10)
        a, b = sorted((xa, xb))
        hyp = math.hypot(L, Z0)
        ang = math.atan2(Z0, L)
        K.append([(xa + xb) / 2 + s * math.sin(ang) * .08, -.8, Z0 / 2 - math.cos(ang) * .08, hyp / 2, .66, .08, 0. if s < 0 else math.pi, ang])
        T.coll((a, -1.55, 0), (b, -1.45, Z0 * .5 + .9), K)
        B.tourne(xa, -1.45, [(0, .12), (.2, .08), (1.0, .07), (1.08, .12), (1.2, .001)], T.FER, 10)
    T.monde(B, (mx - 1.02, -1.45, Z0 - .2), (mx + 1.02, -.05, Z0), PIERRE_C)
    T.coll((mx - 1.0, -1.45, Z0 - .15), (mx + 1.0, 0, Z0), K)
    T.coll((mx - 1.0, -1.55, Z0), (mx + 1.0, -1.45, Z0 + 1.0), K)
    for x in (mx - .95, mx + .95):
        T.monde(B, (x - .14, -1.45, 0), (x + .14, -1.2, Z0 - .2), PIERRE_C)
    T.garde_fer(B, mx - 1.0, mx + 1.0, -1.45, Z0, T.FER)
    T.monde(B, (mx - .9, -1.3, 0), (mx + .9, -.02, .04), T.DALLE)


# ------------------------------------------------------------------ grilles et jardins
def grille(B, g, a, b, motif, h=1.45, y=0.):
    """Clôture de fer sur murette de x = a à x = b : « lances », « gothique », « volutes » ou « mais » (tiges et épis)."""
    if b - a < .3:
        return
    T.monde(B, (a, y - .13, 0), (b, y + .13, .30), PIERRE_C)
    T.monde(B, (a, y - .16, .30), (b, y + .16, .36), PIERRE_C)
    for zz, e in ((.44, .03), (.60, .016), (h - .18, .032)):
        B.poutre((a, y, zz), (b, y, zz), .034, e, FONTE_NOIRE)
    pas = .115 if motif != "gothique" else .15
    xs = np.arange(a + .06, b - .02, pas)
    for i, x in enumerate(xs):
        x = float(x)
        haut = h + (.0 if motif != "lances" else .06 * (i % 2))
        B.tube([(x, y, .36), (x, y, haut - .04)], .0085, FONTE_NOIRE, 5)
        if motif == "lances":
            B.tourne(x, y, [(haut - .04, .01), (haut + .02, .028), (haut + .13, .002)], FONTE_NOIRE, 6)
        elif motif == "gothique":
            if i + 1 < len(xs):
                x2 = float(xs[i + 1])
                B.tube([(x, y, h - .18), (x + pas * .2, y, h - .03), (x + pas * .5, y, h + .07), (x2 - pas * .2, y, h - .03), (x2, y, h - .18)], .007, FONTE_NOIRE, 4)
                B.tourne(x + pas * .5, y, [(h + .05, .009), (h + .09, .022), (h + .15, .002)], FONTE_NOIRE, 6)
        elif motif == "volutes":
            B.tourne(x, y, [(haut - .04, .009), (haut, .022), (haut + .04, .009)], FONTE_NOIRE, 6)
            if i % 3 == 1:
                for zz, s in ((.78, 1), (h - .38, -1)):
                    for k in (-1, 1):
                        B.tube([(x + k * (pas * .8 - .08 * (1 - q / 7) * math.cos(q)), y, zz + s * .08 * (1 - q / 7) * math.sin(q)) for q in np.linspace(0, 1.7 * math.pi, 14)], .006, FONTE_NOIRE, 4)
        else:                                                # tiges de maïs : épis et feuilles
            B.tourne(x, y, [(haut - .1, .009), (haut - .04, .026), (haut + .05, .022), (haut + .11, .002)], FONTE_NOIRE, 6)
            if i % 4 == 0:
                for zz in (.7, .9, 1.1):
                    for k in (-1, 1):
                        B.tube([(x, y, zz), (x + k * .06, y, zz + .09), (x + k * .12, y, zz + .06)], [.009, .007, .002], FONTE_NOIRE, 4)
    if motif != "gothique":
        for x in np.arange(a + .15, b - .12, .46):
            T.anneau(B, (x, y, h - .30), .085, FONTE_NOIRE, .006, 12)


def pilier(B, x, y, motif):
    if motif == "mais":
        B.tourne(x, y, [(0, .16), (.34, .12), (.4, .075), (1.55, .055), (1.65, .1)], FONTE_NOIRE, 12)
        for k in range(14):
            B.tourne(x + .07 * math.cos(k * 2.4), y + .07 * math.sin(k * 2.4), [(1.55 + k * .012, .012), (1.62 + k * .012, .024), (1.7 + k * .012, .004)], FONTE_NOIRE, 5)
        urne(B, x, y, 1.7, FONTE_NOIRE, .5)
        return 2.0
    T.monde(B, (x - .24, y - .24, 0), (x + .24, y + .24, 1.7), PIERRE_C)
    T.monde(B, (x - .30, y - .30, 1.7), (x + .30, y + .30, 1.82), PIERRE_C)
    T.monde(B, (x - .27, y - .27, 0), (x + .27, y + .27, .42), PIERRE_C)
    return 1.82


def buis(B, g, p, q, h=.34, l=.32, n=120):
    """Bordure de buis taillée de p à q (plan)."""
    p, q = np.array((*p, 0.)), np.array((*q, 0.))
    L = float(np.linalg.norm(q - p))
    d = (q - p) / max(L, 1e-6)
    B.poutre(p + (0, 0, h * .42), q + (0, 0, h * .42), l * .7, h * .84, T.BUIS)
    for u in np.arange(.08, L, .2):
        T.feuillage(B, g, p + d * u + (0, 0, h * .62), (.16, l * .5 if abs(d[0]) > .5 else .14, h * .42), n, [T.BUIS], (.03, .055))


def crepe(B, g, x, y, fleur, h=3.2):
    for k in range(4):
        a = k * 1.6 + g.random()
        B.tube([(x, y, 0), (x + .2 * math.cos(a), y + .2 * math.sin(a), h * .4), (x + .55 * math.cos(a), y + .5 * math.sin(a), h * .75)], [.055, .038, .016], T.ECORCE, 6)
    for k in range(9):
        c = (x + g.uniform(-.85, .85), y + g.uniform(-.7, .7), h * .72 + g.uniform(-.35, .75))
        T.feuillage(B, g, c, (.55, .5, .38), 130, [T.BUIS], (.05, .085)), T.feuillage(B, g, (c[0], c[1], c[2] + .26), (.42, .38, .24), 120, [fleur], (.045, .08))


def figure(B, x, y, z, a, mat, e=1.):
    """Figure drapée tenant la vasque : jupe à plis, buste, tête, bras levés."""
    c, s = math.cos(a), math.sin(a)
    B.tourne(x, y, [(z, .15 * e), (z + .1 * e, .14 * e), (z + .42 * e, .09 * e), (z + .56 * e, .07 * e), (z + .7 * e, .095 * e), (z + .79 * e, .05 * e), (z + .82 * e, .028 * e)], mat, 12)
    for k in range(8):
        b = k * math.tau / 8
        B.tube([(x + r * e * math.cos(b), y + r * e * math.sin(b), z + q * e) for r, q in ((.15, .02), (.11, .3), (.075, .55))], .014 * e, mat, 4)
    B.tourne(x, y, [(z + .81 * e, .028 * e), (z + .86 * e, .052 * e), (z + .93 * e, .055 * e), (z + .99 * e, .035 * e), (z + 1.01 * e, .004)], mat, 10)
    for k in (-1, 1):
        B.tube([(x - s * k * .08 * e, y + c * k * .08 * e, z + .73 * e), (x - s * k * .17 * e + c * .03, y + c * k * .17 * e + s * .03, z + .9 * e), (x - s * k * .1 * e, y + c * k * .1 * e, z + 1.1 * e)],
               [.024 * e, .019 * e, .014 * e], mat, 6)


def margelle(B, x, y, r, mat, n=28, h=.42):
    for k in range(n):
        a, b = k * math.tau / n, (k + 1) * math.tau / n
        B.poutre((x + r * math.cos(a), y + r * math.sin(a), h / 2), (x + r * math.cos(b), y + r * math.sin(b), h / 2), .2, h, mat)
        B.poutre((x + r * math.cos(a), y + r * math.sin(a), h + .03), (x + r * math.cos(b), y + r * math.sin(b), h + .03), .3, .07, mat)
    T.pan(B, [(x + r * math.cos(a), y + r * math.sin(a), h - .1) for a in np.linspace(0, math.tau, n + 1)[:-1]], T.EAU_V)


def fontaine_statues(B, g, x, y, r=1.45):
    margelle(B, x, y, r, PIERRE_C)
    B.tourne(x, y, [(.2, .42), (.55, .34), (.62, .24), (.95, .2), (1.0, .36), (1.07, .3)], PIERRE_C, 16)
    for k in range(3):
        a = k * math.tau / 3 + .5
        figure(B, x + .2 * math.cos(a), y + .2 * math.sin(a), 1.05, a, STATUE, .92)
    B.tourne(x, y, [(2.02, .08), (2.1, .14), (2.14, .55), (2.22, .62), (2.24, .52)], STATUE, 24)
    T.pan(B, [(x + .53 * math.cos(a), y + .53 * math.sin(a), 2.215) for a in np.linspace(0, math.tau, 17)[:-1]], T.EAU_V)
    B.tourne(x, y, [(2.2, .09), (2.45, .05), (2.55, .22), (2.6, .24), (2.62, .06), (2.78, .05), (2.9, .1), (3.0, .004)], STATUE, 14)
    for k in range(12):
        a = k * math.tau / 12
        B.tube([(x + q * math.cos(a), y + q * math.sin(a), z) for q, z in ((.55, 2.2), (.72, 2.28), (.88, 2.05), (.99, 1.5), (1.04, .9), (1.06, .36))], .007, T.JET, 4)


def bassin_long(B, g, x, y0, y1, l=1.7):
    """Miroir d'eau rectangulaire bordé de pierre, avec jets croisés."""
    for a, b in (((x - l / 2 - .28, y0 - .28), (x + l / 2 + .28, y0)), ((x - l / 2 - .28, y1), (x + l / 2 + .28, y1 + .28)), ((x - l / 2 - .28, y0), (x - l / 2, y1)), ((x + l / 2, y0), (x + l / 2 + .28, y1))):
        T.monde(B, (*a, 0), (*b, .2), PIERRE_C)
    T.monde(B, (x - l / 2, y0, .02), (x + l / 2, y1, .1), T.EAU_V)
    for y in np.arange(y0 + .7, y1 - .4, 1.1):
        for s in (-1, 1):
            B.tube([(x + s * (l / 2 - u * l * .42), float(y), .16 + .75 * math.sin(math.pi * u * .9)) for u in np.linspace(0, 1, 8)], .007, T.JET, 4)


def jardin(nom, lot_, S, L, recul, porte_x, seed):
    """Jardin clos devant la maison : grille et piliers à lanternes, allée de briques, parterres de buis, pièce d'eau, arbres et massifs."""
    g, B, V = random.Random(seed), T.Bois(), T.Bois()
    motif, theme = S.get("grille", "lances"), S.get("jardin", "parterres")
    K = T.lot(lot_)["boites"]
    T.monde(B, (-L / 2, 0, -.2), (L / 2, recul + 17, .02), T.HERBE)
    perron = S["style"] == "perron"
    pied = recul - (1.6 if perron else .32 * max(3, int(S.get("Z0", 1.15) / .17)) + .1)
    T.monde(B, (porte_x - .95, -.05, 0), (porte_x + .95, pied + .1, .032), T.PAVE)
    for s in (-1, 1):
        T.monde(B, (porte_x + s * .95 - .08, 0, .02), (porte_x + s * .95 + .08, pied, .09), T.BRIQUE)
    # clôture, portail et piliers
    for a, b in ((-L / 2 + .2, porte_x - 1.45), (porte_x + 1.45, L / 2 - .2)):
        grille(B, g, a, b, motif)
        T.coll((a, -.16, 0), (b, .16, 1.55), K)
        buis(V, g, (a + .25, .62), (b - .25, .62), .78, .5, 150)
    for x in (porte_x - 1.25, porte_x + 1.25):
        h = pilier(B, x, 0, motif)
        T.lanterne(B, x, 0, h + .36)
        B.tourne(x, 0, [(h, .06), (h + .2, .035)], FONTE_NOIRE, 6)
        T.coll((x - .25, -.25, 0), (x + .25, .25, h), K)
    T.lot(lot_)["lampes"].append((porte_x - 1.25, -.05, 2.3, 9., "reverbere"))
    for x in (-L / 2 + .2, L / 2 - .2):
        pilier(B, x, 0, motif)
    for s in (-1, 1):                                        # vantaux ouverts vers le jardin
        ang = math.radians(83)
        p0 = np.array((porte_x + s * 1.0, .1, 0.))
        d = np.array((-s * math.cos(ang), math.sin(ang), 0.))
        for k in range(8):
            p = p0 + d * (.05 + k * .112)
            top = 1.4 + .22 * math.sin(math.pi * (k + .5) / 16)
            B.tube([p + (0, 0, .1), p + (0, 0, top)], .0085, FONTE_NOIRE, 5)
            B.tourne(float(p[0]), float(p[1]), [(top, .011), (top + .04, .024), (top + .11, .002)], FONTE_NOIRE, 6)
        for zz in (.16, .55, 1.2):
            B.poutre(p0 + (0, 0, zz), p0 + d * .87 + (0, 0, zz), .03, .035, FONTE_NOIRE)
        T.coll((porte_x + s * 1.05 - .06, .1, 0), (porte_x + s * 1.05 + .06, 1.0, 1.5), K)
    for x in (-L / 2 + .12, L / 2 - .12):                    # haies mitoyennes
        for y in np.arange(.5, recul + 2.0, .5):
            T.feuillage(V, g, (x, y, .62), (.26, .32, .62), 170, [T.BUIS], (.035, .065))
        T.coll((x - .22, .2, 0), (x + .22, recul + 2.2, 1.2), K)
    # parterres de part et d'autre de l'allée
    y0, y1 = 1.25, pied - 1.1
    for s in (-1, 1):
        xa, xb = porte_x + s * 1.35, s * (L / 2 - 1.1)
        a, b = min(xa, xb), max(xa, xb)
        if b - a < 1.2 or y1 - y0 < 1.5:
            continue
        for p, q in (((a, y0), (b, y0)), ((b, y0), (b, y1)), ((b, y1), (a, y1)), ((a, y1), (a, y0))):
            buis(V, g, p, q, .36, .3, 90)
        cx, cy, r = (a + b) / 2, (y0 + y1) / 2, min(b - a, y1 - y0) / 2 - .55
        piece_eau = (theme == "statues" and s == (1 if porte_x <= 0 else -1)) or (theme == "vasques")
        if theme == "bassin" and s == (1 if porte_x <= 0 else -1):
            bassin_long(B, g, cx, y0 + .9, y1 - .9, min(1.7, b - a - 1.8))
            T.coll((cx - 1.2, y0 + .6, 0), (cx + 1.2, y1 - .6, .35), K)
        elif piece_eau and r > 1.15:
            rr = min(1.5, r)
            if theme == "statues":
                fontaine_statues(B, g, cx, cy, rr)
            else:
                gd_abords.fontaine(T, B, g, cx, cy)
            T.coll((cx - rr - .1, cy - rr - .1, 0), (cx + rr + .1, cy + rr + .1, .55), K)
            T.lot(lot_)["vie"].setdefault("sons", []).append(dict(nom="fontaine_0", p=[cx, cy, 1.0], rayon=1.0, portee=11.0, vol=.45))
        elif r > .5:
            for k in range(20):
                c0, c1 = k * math.tau / 20, (k + 1) * math.tau / 20
                buis(V, g, (cx + r * math.cos(c0), cy + r * math.sin(c0)), (cx + r * math.cos(c1), cy + r * math.sin(c1)), .3, .24, 45)
            urne(B, cx, cy, .35, PIERRE_C, 1.5)
            T.monde(B, (cx - .2, cy - .2, 0), (cx + .2, cy + .2, .35), PIERRE_C)
            T.feuillage(V, g, (cx, cy, 1.15), (.34, .34, .22), 150, [g.choice(MASSIFS)], (.045, .08))
            T.coll((cx - .3, cy - .3, 0), (cx + .3, cy + .3, 1.0), K)
        fl = g.sample(MASSIFS, 2)
        for _ in range(int((b - a) * (y1 - y0) * 1.5)):
            x, y = g.uniform(a + .35, b - .35), g.uniform(y0 + .35, y1 - .35)
            d = math.hypot(x - cx, y - cy)
            if (piece_eau or theme == "bassin") and (d < 1.85 or (theme == "bassin" and abs(x - cx) < 1.3)):
                continue
            if abs(d - r) < .35 or d < .5:
                continue
            T.feuillage(V, g, (x, y, .12), (.24, .24, .1), 30, [T.BUIS if g.random() < .45 else T.GAZON], (.04, .09))
            if d > r + .2 or d < r - .4:
                T.feuillage(V, g, (x, y, .24), (.2, .2, .07), 34, [fl[int(d > r)]], (.032, .058))
    # plantations contre la galerie
    for x in np.arange(-L / 2 + 1.0, L / 2 - .9, 1.15):
        if abs(x - porte_x) > (3.6 if perron else 2.2) and abs(x) < S["W"] / 2 + .6:
            y = recul - (2.1 if perron else .75)
            gd_abords.bananier_azalees(T, V, g, float(x), y, [g.choice(MASSIFS), g.choice(MASSIFS)])
    # arbres d'agrément
    cote = 1 if porte_x <= 0 else -1
    gd_abords.magnolia(T, V, g, cote * (L / 2 - 1.9), recul * .42 + g.uniform(-.5, .5)) if theme != "palmiers" else None
    if theme == "palmiers":
        for x, y, hh in ((-L / 2 + 1.7, recul - 2.0, 5.6), (L / 2 - 1.7, recul - 2.6, 6.2), (-L / 2 + 1.4, 2.2, 4.0), (L / 2 - 1.3, 2.6, 4.6)):
            T.palmier(V, g, x, y, hh)
            T.coll((x - .2, y - .2, 0), (x + .2, y + .2, 3.), K)
    crepe(V, g, -L / 2 + 1.1, 1.5, T.FL_ROSE), crepe(V, g, L / 2 - 1.1, 1.6, T.FL_BLANC)
    crepe(V, g, -cote * (L / 2 - 1.4), recul - 1.2, g.choice((T.FL_ROSE, T.FL_MAUVE, T.FL_ROUGE)), 3.8)
    for x in (-L / 2 + 1.6, L / 2 - 1.6):
        gd_abords.camelia(T, V, g, x, recul + 1.8)
    for x in np.arange(-L / 2 + 1.5, L / 2 - 1.4, 2.2):      # colliers oubliés
        if abs(x - porte_x) > 2.0 and g.random() < .35:
            gd_abords.chapelet(T, B, (float(x), -.04, 1.5), (float(x) + g.uniform(.2, .4), -.04, 1.5), g.uniform(.2, .45), g.choice((T.PERLE_V, T.PERLE_O, T.PERLE_M)))
    # flancs de la maison : bananiers, palissade du fond
    for s in (-1, 1):
        if L / 2 - S["W"] / 2 > 1.6:
            for y in np.arange(recul + 4.0, recul + 14.0, 3.0):
                (T.bananier if g.random() < .5 else T.palmier)(V, g, s * (L / 2 - .9), float(y))
            T.coll((s * (L / 2 - .9) - .35, recul + 3.0, 0), (s * (L / 2 - .9) + .35, recul + 15.0, 1.6), K)
    K += gd_abords.BOITES                                    # troncs posés par les fonctions de gd_abords
    gd_abords.BOITES.clear()
    T.ecrit(nom, B)
    T.ecrit(nom + "_vegetation", V)
    T.lot(lot_)["modules"] += [nom] + ([nom + "_vegetation"] if V.n else [])
