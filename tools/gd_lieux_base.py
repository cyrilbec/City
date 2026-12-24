"""Socle des lieux du Garden District (chantier M40) : cimetière, café d'angle, maisons, hôtel.
Reprend les pièces et les matières de tools/gd_export.py (exécuté jusqu'à son main), ajoute les matières et les objets communs.
Repère d'un lot : façade sur la rue en y = 0, regard vers -y, x = 0 au milieu du lot, z = 0 au niveau du jardin."""
import math
import random
import re
from pathlib import Path

import bpy
import numpy as np

_src = Path(__file__).resolve().parent / "gd_export.py"
G = {"__file__": str(_src), "__name__": "gd_export_socle"}
exec(compile(re.split(r"(?m)^(?:def main\(|import gd_)", _src.read_text(encoding="utf-8"))[0], str(_src), "exec"), G)   # tout ce qui précède main()
globals().update({k: v for k, v in G.items() if not k.startswith("__")})


def matiere(nom, dossier, c, zoom=.5, rug=-1., crasse=0.):
    i = tex(nom, dossier, c, zoom, rug)
    if crasse:
        MATIERES[nom]["crasse"] = crasse
    return i


# ------------------------------------------------------------------ matières propres
CHAUX = matiere("gd_chaux", "peeling_painted_wall", (.47, .45, .40), .5, crasse=.85)
CHAUX_GRISE = matiere("gd_chaux_grise", "damaged_plaster", (.40, .39, .35), .45, crasse=.85)
CHAUX_OCRE = matiere("gd_chaux_ocre", "worn_plaster_wall", (.50, .36, .21), .45, crasse=.8)
CHAUX_ROSEE = matiere("gd_chaux_rosee", "damaged_plaster", (.48, .32, .27), .45, crasse=.8)
VIEILLE_BRIQUE = matiere("gd_vieille_brique", "large_red_bricks", (.30, .14, .095), .8, crasse=.8)
MARBRE = matiere("gd_marbre", "megascans_white_marble", (.48, .465, .43), .7, .35, .6)
MARBRE_GRIS = matiere("gd_marbre_gris", "megascans_white_marble", (.34, .35, .36), .9, .25)
PIERRE = matiere("gd_pierre_taillee", "stone_pavers", (.44, .41, .35), .45, crasse=.5)
GRAVIER = matiere("gd_gravier", "aerial_asphalt_01", (.19, .175, .14), 1.3)
DAMIER = matiere("gd_damier", "checkered_pavement_tiles", (.55, .52, .46), .55, .3)
CARREAU = matiere("gd_carreau", "floor_tiles_02", (.48, .28, .18), .5, .35)
DALLE = matiere("gd_dalle", "large_grey_tiles", (.52, .47, .39), .45, .4)
MUR_CAFE = matiere("gd_mur_cafe", "painted_plaster_wall", (.16, .30, .24), .5)
MUR_HALL = matiere("gd_mur_hall", "painted_plaster_wall", (.075, .10, .13), .5)
CERISIER = matiere("gd_cerisier", "lacquered_cherry_wood", (.26, .085, .035), .9, .22)
PALMIER_TRONC = matiere("gd_palmier_tronc", "palm_tree_bark", (.22, .17, .11), 1.0)
ECORCE = matiere("gd_ecorce", "jolcham_oak_bark_01", (.17, .13, .09), 1.0)
VERT_ROUILLE = matiere("gd_vert_rouille", "green_metal_rust", (.09, .17, .13), .8)
CLIN_JAUNE = matiere("gd_clin_jaune", "white_planks_clean", (.70, .48, .16), .6, .6, .5)
CLIN_MENTHE = matiere("gd_clin_menthe", "white_planks_clean", (.30, .52, .40), .6, .6, .5)
CLIN_BLEU = matiere("gd_clin_bleu", "white_planks_clean", (.26, .40, .55), .6, .6, .5)
CLIN_GRIS = matiere("gd_clin_gris", "wood_peeling_paint_weathered", (.42, .45, .46), .7, .6, .45)
ENDUIT_BLEU = matiere("gd_enduit_bleu", "painted_plaster_wall", (.40, .52, .60), .45, crasse=.45)
ENDUIT_OCRE = matiere("gd_enduit_ocre", "worn_plaster_wall", (.60, .30, .11), .4, crasse=.65)
ENDUIT_ROSE = matiere("gd_enduit_rose", "painted_plaster_wall", (.60, .34, .30), .45, crasse=.45)
ENDUIT_BLANC = matiere("gd_enduit_blanc", "painted_plaster_wall", (.72, .69, .61), .45, crasse=.35)
TOIT_GRIS = matiere("gd_toit_gris", "grey_roof_tiles_02", (.15, .15, .16), .6)
ZINC = uni("gd_zinc", (.19, .21, .22), .38, .8)
ROUILLE = uni("gd_rouille", (.075, .030, .014), .65, .55)
VOLET_ROUGE = uni("gd_volet_rouge", (.19, .018, .014), .4)
VOLET_BLEU = uni("gd_volet_bleu", (.018, .055, .15), .4)
TOILE_VERTE = uni("gd_toile_verte", (.016, .085, .052), .8)
TOILE_CREME = uni("gd_toile_creme", (.74, .66, .48), .8)
TOILE_ROUGE = uni("gd_toile_rouge", (.30, .030, .022), .8)
TOILE_BLANCHE = uni("gd_toile_blanche", (.75, .73, .68), .85)
VELOURS = uni("gd_velours", (.012, .075, .085), .85)
VELOURS_OCRE = uni("gd_velours_ocre", (.33, .14, .025), .85)
TAPIS_M = uni("gd_tapis", (.14, .016, .016), .95)
TAPIS_OR = uni("gd_tapis_or", (.33, .21, .06), .95)
CHROME = uni("gd_chrome", (.62, .62, .63), .09, 1.)
CUIVRE = uni("gd_cuivre", (.62, .24, .11), .2, 1.)
MIROIR = uni("gd_miroir", (.75, .77, .76), .02, 1.)
ARDOISINE = uni("gd_ardoisine", (.012, .018, .016), .7)
CRAIE = uni("gd_craie", (.70, .70, .66), .9)
PORCELAINE = uni("gd_faience", (.78, .77, .72), .12)
TERRE = uni("gd_terre_cuite", (.36, .12, .050), .75)
CAFE_BRUN = uni("gd_cafe_brun", (.030, .012, .005), .25)
PAIN = uni("gd_pain", (.50, .25, .065), .6)
SUCRE = uni("gd_sucre", (.80, .76, .68), .7)
FRAISE = uni("gd_fraise", (.40, .012, .020), .35)
CIRE_B = uni("gd_cire", (.72, .66, .48), .5)
AMPOULE = uni("gd_ampoule", (1., .62, .26), .2, 0., 9.)
MOSAIQUE = uni("gd_mosaique", (.030, .30, .34), .1)
MOSAIQUE2 = uni("gd_mosaique_fonce", (.012, .11, .19), .1)
TOILE1 = uni("gd_tableau_vert", (.045, .10, .055), .6)
TOILE2 = uni("gd_tableau_ocre", (.30, .17, .05), .6)
OR = uni("gd_or", (.70, .46, .13), .28, 1.)
NOIR = uni("gd_noir_laque", (.008, .008, .009), .35)
MOUSSE = feuille("f_lierre_gd_mousse", (.040, .062, .012), (.095, .105, .022), .8)
FOUGERE = feuille("f_lierre_gd_fougere", (.055, .135, .022), (.095, .185, .035))
PALME = feuille("f_lierre_gd_palme", (.040, .105, .022), (.095, .165, .040), .4)
BANANIER = feuille("f_lierre_gd_bananier", (.085, .19, .030), (.14, .25, .045), .4)
MAGNOLIA = feuille("f_lierre_gd_grandiflora", (.014, .045, .016), (.038, .080, .026), .25)
FL_ROUGE = feuille("f_fleur_gd_ecarlate", (.48, .012, .020), (.60, .060, .050))
FL_JAUNE = feuille("f_fleur_gd_jaune", (.80, .45, .030), (.85, .62, .08))
FL_MAUVE = feuille("f_fleur_gd_violine", (.28, .055, .42), (.45, .13, .55))
FL_BOUG = feuille("f_fleur_gd_bougainvillee", (.62, .012, .22), (.75, .05, .38))
FLEURS = (FL_ROSE, FL_BLANC, FL_ROUGE, FL_JAUNE, FL_MAUVE)


def verre_m(nom, c, rug=.05):
    MATIERES[nom] = dict(genre="verre", c=c, rug=rug)
    NOMS.append(nom)
    return len(NOMS) - 1


VERRE = verre_m("gd_verre", (.45, .55, .55))
EAU = verre_m("gd_eau_piscine", (.10, .55, .62), .02)


# ------------------------------------------------------------------ outils
def ajoute(B, S):
    """Verse la pièce S (Bois local, orienté) dans B."""
    B.v += [B.monde(v) for v in S.v]                     # B peut être lui-même une pièce orientée
    B.f += [[i + B.n for i in f] for f in S.f]
    B.uv += S.uv
    B.m += S.m
    B.n += S.n


def local(o, cap=0.):
    return Bois(o, cap)


def mur(B, p, q, z0, z1, ep, mat, baies=(), mi=None):
    """Mur droit de p à q percé de baies (s0, s1, bas, haut). La face gauche (en allant de p à q) prend la matière `mi` (intérieur)."""
    p, q = np.array(p, float), np.array(q, float)
    L = np.linalg.norm(q - p)
    d = (q - p) / L
    n = np.array((-d[1], d[0])) * ep / 2
    S = sorted({0., float(L)} | {float(v) for b in baies for v in b[:2]})
    for s0, s1 in zip(S[:-1], S[1:]):
        if s1 - s0 < 1e-3:
            continue
        T = [(z0, z1)]
        for a, b, c, e in baies:
            if a - 1e-4 <= s0 and s1 <= b + 1e-4:
                T = [w for t0, t1 in T for w in ((t0, min(t1, c)), (max(t0, e), t1)) if w[1] - w[0] > .02]
        for t0, t1 in T:
            A, C = p + d * s0, p + d * s1
            P = lambda w, k, z: (w[0] + k * n[0], w[1] + k * n[1], z)
            for k, m, (u, v) in ((-1, mat, (A, C)), (1, mat if mi is None else mi, (C, A))):
                su, sv = (s0, s1) if k < 0 else (s1, s0)
                B.faces([P(u, k, t0), P(v, k, t0), P(v, k, t1), P(u, k, t1)], [(0, 1, 2, 3)], [[(su, t0), (sv, t0), (sv, t1), (su, t1)]], m)
            for z, o in ((t1, 1), (t0, -1)):
                V = [P(A, -1, z), P(C, -1, z), P(C, 1, z), P(A, 1, z)][::o]
                B.faces(V, [(0, 1, 2, 3)], [[(s0, 0), (s1, 0), (s1, ep), (s0, ep)][::o]], mat)
            for w, o in ((A, 1), (C, -1)):
                V = [P(w, 1, t0), P(w, -1, t0), P(w, -1, t1), P(w, 1, t1)][::o]
                B.faces(V, [(0, 1, 2, 3)], [[(0, t0), (ep, t0), (ep, t1), (0, t1)][::o]], mat)


def texte(B, s, o, taille, mat, cap=0., ep=.012, plat=False):
    """Lettres en relief, centrées en o ; debout, lues depuis -y (avant rotation `cap`), ou couchées (plat)."""
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y, cu.extrude, cu.resolution_u = s, taille, "CENTER", "CENTER", ep / 2, 3
    ob = bpy.data.objects.new("t", cu)
    bpy.context.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    S = local(o, cap)
    V = [(v.co.x, v.co.y, v.co.z) if plat else (v.co.x, -v.co.z, v.co.y) for v in me.vertices]
    if V:
        S.faces(V, [tuple(p.vertices) for p in me.polygons], [[(V[i][0], V[i][2]) for i in p.vertices] for p in me.polygons], mat)
        ajoute(B, S)
    bpy.data.meshes.remove(me), bpy.data.objects.remove(ob), bpy.data.curves.remove(cu)


def tache(B, g, x, y, z, rx, rz, mat, cap=0., n=17):
    """Plaque irrégulière plaquée sur un mur (enduit tombé, coulure, mousse)."""
    S = local((x, y, z), cap)
    P = []
    for k in range(n):
        a = k * math.tau / n
        r = g.uniform(.72, 1.1)
        P.append((math.cos(a) * rx * r, 0, math.sin(a) * rz * r))
    S.faces(P, [tuple(range(n))], [[(p[0], p[2]) for p in P]], mat)
    ajoute(B, S)


def fissure(B, g, x, y, z, h, cap=0.):
    S = local((x, y, z), cap)
    P = [(0, 0, 0)]
    for k in range(1, 7):
        P.append((P[-1][0] + g.uniform(-.07, .07), 0, -h * k / 6))
    S.tube(P, [.004 * (1 - k / 7) + .001 for k in range(7)], NOIR, 3)
    ajoute(B, S)


def touffe(B, g, x, y, z, r, mat, n=40, h=None):
    """Brins arqués en bouquet (herbe folle, fougère basse)."""
    h = h or r * 1.2
    for _ in range(n):
        a, l = g.uniform(0, math.tau), g.uniform(.5, 1.) * r
        c, s = math.cos(a), math.sin(a)
        w = r * .07
        p0, p1, p2 = np.array((x, y, z)), np.array((x + c * l * .55, y + s * l * .55, z + h * g.uniform(.6, 1.))), np.array((x + c * l, y + s * l, z + h * g.uniform(.2, .6)))
        d = np.array((-s, c, 0)) * w
        B.faces([p0 - d * .4, p0 + d * .4, p1 + d, p1 - d], [(0, 1, 2, 3)], [((0, 0), (1, 0), (1, .5), (0, .5))], mat)
        B.faces([p1 - d, p1 + d, p2], [(0, 1, 2)], [((0, .5), (1, .5), (.5, 1))], mat)


def palme(B, g, p0, a, L, monte, mat=PALME, folioles=22):
    """Une palme : nervure arquée et folioles retombantes."""
    c, s = math.cos(a), math.sin(a)
    P = lambda t: np.array(p0, float) + (c * L * t, s * L * t, monte * math.sin(t * 2.1) - .55 * L * t * t)
    B.tube([P(t) for t in np.linspace(0, 1, 9)], [.018 * (1 - t) + .003 for t in np.linspace(0, 1, 9)], mat, 3)
    for k in range(folioles):
        t = .1 + .88 * k / folioles
        p, q = P(t), P(t + .02)
        d = (q - p) / (np.linalg.norm(q - p) + 1e-9)
        l = L * .26 * (1 - (t - .45) ** 2 * 1.6)
        for sg in (-1, 1):
            u = np.array((-s * sg, c * sg, -.45 - g.random() * .25)) * l + d * l * .55
            B.faces([p, p + u * .5 + d * .045, p + u, p + u * .5 - d * .03], [(0, 1, 2, 3)], [((0, .5), (.5, 1), (1, .5), (.5, 0))], mat)


def palmier(B, g, x, y, h=4.5, z=0.):
    pench = (g.uniform(-.25, .25), g.uniform(-.25, .25))
    P = [(x + pench[0] * t * t, y + pench[1] * t * t, z + h * t) for t in np.linspace(0, 1, 9)]
    B.tube(P, [.20 - .07 * t for t in np.linspace(0, 1, 9)], PALMIER_TRONC, 12)
    for k in range(int(h / .17)):
        t = k * .17 / h
        B.tourne(x + pench[0] * t * t, y + pench[1] * t * t, [(z + h * t, .205 - .07 * t), (z + h * t + .035, .235 - .07 * t), (z + h * t + .06, .19 - .07 * t)], PALMIER_TRONC, 10)
    top = np.array(P[-1])
    B.tourne(top[0], top[1], [(top[2] - .1, .13), (top[2] + .15, .2), (top[2] + .5, .07)], PALME, 10)
    for k in range(15):
        palme(B, g, top + (0, 0, .3), k * 2.4 + g.random(), g.uniform(1.7, 2.3), g.uniform(.3, 1.4))


def bananier(B, g, x, y, z=0., n=4):
    for i in range(n):
        px, py, h = x + g.uniform(-.45, .45), y + g.uniform(-.35, .35), g.uniform(1.1, 2.0)
        B.tube([(px, py, z), (px + .03, py, z + h)], [.07, .04], BANANIER, 8)
        for k in range(5):
            a = k * 1.3 + i
            c, s = math.cos(a), math.sin(a)
            L = g.uniform(.9, 1.4)
            P = [np.array((px + c * L * t, py + s * L * t, z + h + L * (1.1 * t - 1.0 * t * t))) for t in np.linspace(0, 1, 7)]
            lar = [.02, .22, .30, .30, .24, .14, .01]
            d = np.array((-s, c, 0))
            for j in range(6):
                for sg in (-1, 1):
                    V = [P[j], P[j] + d * sg * lar[j] + (0, 0, .06), P[j + 1] + d * sg * lar[j + 1] + (0, 0, .06), P[j + 1]]
                    B.faces(V[::sg], [(0, 1, 2, 3)], [((0, 0), (1, 0), (1, 1), (0, 1))], BANANIER)
            B.tube(P, .009, BANANIER, 3)


def arbuste(B, g, x, y, r, h, fleur=None, z=0.):
    feuillage(B, g, (x, y, z + h * .55), (r, r, h * .48), int(520 * r * r + 120), [BUIS], (.045, .08))
    if fleur is not None:
        feuillage(B, g, (x, y, z + h * .66), (r * 1.04, r * 1.04, h * .40), int(160 * r * r + 40), [fleur], (.035, .065))


def lierre(B, g, p, q, h, z=0., n=900, fleur=None):
    """Rideau de plante grimpante le long d'un mur, de p à q (plan)."""
    p, q = np.array(p, float), np.array(q, float)
    for _ in range(int(n / 60)):
        t, zz = g.random(), g.random() ** 1.6
        c = p + (q - p) * t
        feuillage(B, g, (c[0], c[1], z + h * (1 - zz)), (.35, .14, .28), 55, [BUIS, GAZON], (.05, .10))
        if fleur is not None and g.random() < .55:
            feuillage(B, g, (c[0], c[1], z + h * (1 - zz) + .1), (.3, .18, .2), 45, [fleur], (.04, .07))


def pot(B, g, x, y, z, r=.2, h=.35, plante="fleurs", mat=TERRE):
    B.tourne(x, y, [(z, r * .65), (z + h * .85, r * .95), (z + h * .86, r * 1.1), (z + h, r * 1.08), (z + h * .98, r * .85)], mat, 14)
    if plante == "fleurs":
        touffe(B, g, x, y, z + h * .9, r * 1.5, GAZON, 30, r * 1.3)
        feuillage(B, g, (x, y, z + h + r * .8), (r * 1.1, r * 1.1, r * .5), 45, [g.choice(FLEURS)], (.03, .055))
    elif plante == "fougere":
        for k in range(11):
            palme(B, g, (x, y, z + h), k * 2.4, r * 2.6, r * 1.3, FOUGERE, 14)
    elif plante == "buis":
        feuillage(B, g, (x, y, z + h + r * 1.1), (r, r, r * 1.3), 380, [BUIS], (.03, .055))


def lanterne_mur(B, x, y, z, cap=0.):
    S = local((x, y, z), cap)
    S.tube([(0, 0, .28), (0, -.2, .30), (0, -.24, .22)], .012, FER, 4)
    S.boite((-.07, -.31, -.08), (.07, -.17, .16), AMPOULE)
    for sx in (-1, 1):
        for sy in (-1, 1):
            S.tube([(sx * .08, -.24 + sy * .08, -.1), (sx * .09, -.24 + sy * .09, .18)], .009, FER, 4)
    S.tourne(0, -.24, [(.18, .15), (.27, .05), (.31, .015)], FER, 4)
    S.tourne(0, -.24, [(-.16, .02), (-.1, .09)], FER, 4)
    ajoute(B, S)


def lustre(B, x, y, z, r=.55, n=8):
    """z : plafond."""
    B.tube([(x, y, z), (x, y, z - .55)], .012, LAITON, 5)
    B.tourne(x, y, [(z - .9, .03), (z - .8, .11), (z - .68, .05), (z - .55, .08)], LAITON, 12)
    for k in range(n):
        a = k * math.tau / n
        c, s = math.cos(a), math.sin(a)
        B.tube([(x + c * r * t, y + s * r * t, z - .8 - .16 * math.sin(t * math.pi) + .08 * t) for t in np.linspace(0, 1, 7)], .012, LAITON, 4)
        px, py = x + c * r, y + s * r
        B.tourne(px, py, [(z - .72, .02), (z - .70, .055), (z - .68, .02)], LAITON, 8)
        B.tube([(px, py, z - .68), (px, py, z - .60)], .012, CIRE_B, 6)
        B.tourne(px, py, [(z - .60, .012), (z - .57, .024), (z - .52, .002)], AMPOULE, 8)
        for t in (.45, .8):
            B.tourne(x + c * r * t, y + s * r * t, [(z - 1.08, .002), (z - 1.02, .022), (z - .96, .002)], CHROME, 5)


def chaise(B, x, y, z, a, mat=CERISIER):
    """Chaise de bistrot en bois courbé ; a = 0 : on est assis en regardant -y (le dossier est en +y)."""
    S = local((x, y, z), a)
    for sx in (-.17, .17):
        S.tube([(sx, -.17, 0), (sx * .9, -.15, .45)], .019, mat, 6)
        S.tube([(sx * 1.1, .22, 0), (sx * .95, .17, .45), (sx, .21, .80)], .019, mat, 6)
    S.tourne(0, 0, [(.43, .20), (.455, .215), (.475, .19), (.47, .01)], mat, 16)
    S.tube([(.17 * math.cos(t), .20 + .04 * math.sin(t), .79 + .14 * math.sin(t)) for t in np.linspace(0, math.pi, 11)], .019, mat, 6)
    S.tube([(.09 * math.cos(t), .20, .53 + .29 * math.sin(t)) for t in np.linspace(0, math.pi, 11)], .012, mat, 5)
    S.tube([(.15 * math.cos(t), .15 * math.sin(t), .18) for t in np.linspace(0, math.tau, 17)], .009, mat, 4)
    ajoute(B, S)


def table_ronde(B, x, y, z, r=.33, plateau=MARBRE, g=None):
    B.tourne(x, y, [(z, .23), (z + .03, .23), (z + .08, .05), (z + .12, .032), (z + .66, .030), (z + .70, .09)], FER, 14)
    B.tourne(x, y, [(z + .70, r), (z + .735, r), (z + .736, .01)], plateau, 24)
    B.tube([(x + r * math.cos(t), y + r * math.sin(t), z + .718) for t in np.linspace(0, math.tau, 29)], .014, LAITON, 6)
    if g is not None:
        for k in range(g.randint(1, 3)):
            a = g.uniform(0, math.tau)
            tasse(B, x + r * .55 * math.cos(a), y + r * .55 * math.sin(a), z + .737, a)


def tasse(B, x, y, z, a=0.):
    B.tourne(x, y, [(z, .065), (z + .008, .07), (z + .012, .03)], PORCELAINE, 14)
    B.tourne(x, y, [(z + .012, .026), (z + .07, .040), (z + .074, .037)], PORCELAINE, 12)
    B.tourne(x, y, [(z + .062, .033), (z + .064, .003)], CAFE_BRUN, 10)
    B.tube([(x + math.cos(a) * (.035 + .022 * math.sin(t)), y + math.sin(a) * (.035 + .022 * math.sin(t)), z + .04 + .022 * math.cos(t)) for t in np.linspace(0, math.pi, 7)], .006, PORCELAINE, 4)


def bouteille(B, x, y, z, mat, h=.30, r=.042):
    B.tourne(x, y, [(z, r), (z + h * .62, r), (z + h * .76, r * .35), (z + h * .97, r * .32), (z + h, r * .42)], mat, 10)


def bocal(B, x, y, z, contenu, r=.075, h=.19):
    B.tourne(x, y, [(z, r * .92), (z + h * .8, r), (z + h * .86, r * .72)], contenu, 12)
    B.tourne(x, y, [(z + h * .86, r * .76), (z + h, r * .72), (z + h * 1.05, r * .2)], CHROME, 12)


def banc(B, x, y, z, a, L=1.5, bois=VOLET_VERT):
    S = local((x, y, z), a)
    for sx in (-L / 2 + .1, L / 2 - .1):
        S.tube([(sx, -.25, 0), (sx, -.2, .42), (sx, .2, .44), (sx, .28, .92)], .025, FER, 6)
        S.tube([(sx, .25, 0), (sx, .2, .44)], .025, FER, 6)
        anneau(S, (sx, 0, .2), .12, FER)
    for k in range(5):
        S.poutre((-L / 2, -.22 + .1 * k, .45), (L / 2, -.22 + .1 * k, .45), .08, .028, bois)
    for k in range(3):
        S.poutre((-L / 2, .23 + .025 * k, .58 + .13 * k), (L / 2, .23 + .025 * k, .58 + .13 * k), .03, .09, bois)
    ajoute(B, S)


def guirlande(B, g, p, q, n=None, pend=.35):
    p, q = np.array(p, float), np.array(q, float)
    P = lambda t: p + (q - p) * t - (0, 0, pend * 4 * t * (1 - t))
    B.tube([P(t) for t in np.linspace(0, 1, 17)], .006, NOIR, 3)
    n = n or max(3, int(np.linalg.norm(q - p) / .55))
    for k in range(n):
        c = P((k + .5) / n)
        B.tourne(c[0], c[1], [(c[2] - .10, .008), (c[2] - .075, .032), (c[2] - .04, .012)], AMPOULE, 6)


def grille(B, g, p, q, h=1.35, muret=.3, pas=.13, lance=True):
    """Grille de fer sur muret de p à q (plan)."""
    p, q = np.array((*p, 0.)), np.array((*q, 0.))
    L = np.linalg.norm(q - p)
    d = (q - p) / L
    if muret:
        B.poutre(p + (0, 0, muret / 2 - .05), q + (0, 0, muret / 2 - .05), .26, muret + .1, BETON)
        B.poutre(p + (0, 0, muret + .02), q + (0, 0, muret + .02), .31, .05, PIERRE)
    for zz, e in ((muret + .14, .03), (h - .12, .035)):
        B.poutre(p + (0, 0, zz), q + (0, 0, zz), .035, e, FER)
    for s in np.arange(pas / 2, L, pas):
        c = p + d * s
        B.tube([c + (0, 0, muret), c + (0, 0, h)], .010, FER, 5)
        if lance:
            B.tourne(c[0], c[1], [(h, .012), (h + .045, .030), (h + .15, .002)], FER, 6)
    for s in list(np.arange(0, L - .5, 2.2)) + [L]:
        c = p + d * s
        B.tourne(c[0], c[1], [(0, .065), (muret + .1, .045), (h + .1, .04), (h + .14, .07), (h + .22, .025), (h + .27, .055), (h + .36, .002)], FER, 8)


# ------------------------------------------------------------------ écriture
LOTS = {}                                                     # nom du lot -> modules, lampes, boites, vie, lieux, copies : tout en repère du lot


def lot(nom):
    return LOTS.setdefault(nom, dict(modules=[], lampes=[], boites=[], vie={}, lieux=[], copies={}))


def solide(nom, a, b):
    """Boîte de collision alignée sur le lot, d'un coin à l'autre."""
    coll(a, b, lot(nom)["boites"])


def solide_o(nom, cx, cy, z0, z1, dx, dy, a=0.):
    """Boîte de collision tournée : centre en plan, demi-côtés dx et dy, angle a."""
    lot(nom)["boites"].append([cx, cy, (z0 + z1) / 2, dx, dy, (z1 - z0) / 2, a, 0.])


def mur_solide(nom, p, q, z0, z1, ep, baies=()):
    """Collisions d'un mur droit percé (mêmes arguments que mur())."""
    p, q = np.array(p, float), np.array(q, float)
    Lg = float(np.linalg.norm(q - p))
    d = (q - p) / Lg
    S = sorted({0., Lg} | {float(v) for b in baies for v in b[:2]})
    for s0, s1 in zip(S[:-1], S[1:]):
        if s1 - s0 < .02:
            continue
        T = [(z0, z1)]
        for a, b, c, e in baies:
            if a - 1e-4 <= s0 and s1 <= b + 1e-4:
                T = [w for t0, t1 in T for w in ((t0, min(t1, c)), (max(t0, e), t1)) if w[1] - w[0] > .02]
        m = p + d * (s0 + s1) / 2
        for t0, t1 in T:
            solide_o(nom, float(m[0]), float(m[1]), t0, t1, (s1 - s0) / 2, ep / 2, math.atan2(d[1], d[0]))


def escalier(B, nom, x0, x1, y_bas, y_haut, z0, z1, mat):
    """Degrés de y_bas à y_haut (z0 à z1), avec leur rampe de collision."""
    n = max(1, int(round((z1 - z0) / .17)))
    for k in range(n):
        a, b = y_bas + (y_haut - y_bas) * k / n, y_haut
        monde(B, (x0, min(a, b), z0 - .02), (x1, max(a, b), z0 + (z1 - z0) * (k + 1) / n), mat)
    rampe(x0, x1, y_bas - (y_haut - y_bas) / n, y_haut - (y_haut - y_bas) / n, z0, z1, lot(nom)["boites"])


def vie(nom, sorte, **q):
    lot(nom)["vie"].setdefault(sorte, []).append(q)


def lieu(nom, titre, texte_, x, y, cap):
    lot(nom)["lieux"].append(dict(nom=titre, texte=texte_, p=[x, y], cap_rad=cap))


def copie(nom, module, x, y, z=0., a=0., e=1.):
    lot(nom)["copies"].setdefault(module, []).append([x, y, z, a, e])


def sortie(lot_, nom, B):
    if B.n:
        ecrit(nom, B)
        globals()["lot"](lot_)["modules"].append(nom)


def lampe(lot_, x, y, z, w, n="galerie"):
    lot(lot_)["lampes"].append((x, y, z, w, n))


def paroi(p, q):
    """Pièce le long d'un mur de p à q : x le long, -y vers le dehors (à droite en marchant), y = 0 dans l'axe du mur."""
    return local((p[0], p[1], 0), math.atan2(q[1] - p[1], q[0] - p[0]))


def vitrage(S, SV, sc, z0, w, h, ep, mat, nx=2, nz=3, casing=True):
    """Châssis vitré qu'on traverse du regard, au milieu d'un mur d'épaisseur ep (pièce paroi)."""
    x0, x1, z1 = sc - w / 2, sc + w / 2, z0 + h
    for x in (x0 + .035, x1 - .035):
        S.boite((x - .035, -.05, z0), (x + .035, .05, z1), mat)
    for z in (z0, z1 - .07):
        S.boite((x0, -.05, z), (x1, .05, z + .07), mat)
    for k in range(1, nx):
        S.boite((x0 + w * k / nx - .018, -.035, z0), (x0 + w * k / nx + .018, .035, z1), mat)
    for k in range(1, nz):
        S.boite((x0, -.035, z0 + h * k / nz - .016), (x1, .035, z0 + h * k / nz + .016), mat)
    SV.faces([(x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1)], [(0, 1, 2, 3)], [((0, 0), (1, 0), (1, 1), (0, 1))], VERRE)
    if casing:
        e = ep / 2
        for x in (x0 - .07, x1 + .07):
            S.boite((x - .07, -e - .05, z0), (x + .07, -e + .03, z1), mat)
        S.boite((x0 - .2, -e - .09, z1), (x1 + .2, -e + .03, z1 + .14), mat)
        S.boite((x0 - .18, -e - .13, z0 - .09), (x1 + .18, e + .06, z0), mat)


def volets(S, sc, z0, w, h, face, mat, ferme=False):
    """Persiennes rabattues contre la façade (plan y = face), ou fermées sur la baie."""
    for s in (-1, 1):
        cx, wv = sc + s * (w / 4 if ferme else 3 * w / 4 + .16), w / 2
        y = face - .03
        for x in (cx - wv / 2 + .035, cx + wv / 2 - .035):
            S.boite((x - .035, y - .025, z0), (x + .035, y + .02, z0 + h), mat)
        for z in (z0, z0 + h * .5 - .04, z0 + h - .08):
            S.boite((cx - wv / 2, y - .025, z), (cx + wv / 2, y + .02, z + .08), mat)
        for z in np.arange(z0 + .11, z0 + h - .1, .08):
            S.poutre((cx - wv / 2 + .05, y, z), (cx + wv / 2 - .05, y, z), .058, .012, mat, roulis=.55)


def battant(S, x, y, z, w, h, a, mat, vitre_=None):
    """Vantail à panneaux, charnière en (x, y), ouvert de l'angle a (0 : vers +x)."""
    T = local((x, y, z), a)
    T.boite((0, -.025, 0), (w, .025, .8), mat), T.boite((0, -.025, h - .14), (w, .025, h), mat)
    for u in (0, w - .12):
        T.boite((u, -.025, .8), (u + .12, .025, h - .14), mat)
    T.boite((.14, -.035, .18), (w - .14, .035, .66), mat)
    if vitre_ is None:
        T.boite((.12, -.015, .8), (w - .12, .015, h - .14), mat)
        T.boite((.2, -.03, 1.0), (w - .2, .03, h - .35), mat)
    else:
        T.boite((w / 2 - .015, -.015, .8), (w / 2 + .015, .015, h - .14), mat), T.boite((.12, -.015, 1.6), (w - .12, .015, 1.64), mat)
    for s in (-.05, .05):
        T.tourne(w - .08, s, [(1.02, .01), (1.04, .03), (1.07, .01)], LAITON, 8)
    ajoute(S, T)
