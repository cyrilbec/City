"""Moulures de l'intérieur de la cathédrale (entablements, corniches à denticules, parapets, voûte, galeries, murs).

Appelé par build_coque.construire() (module `bc` passé en argument : Geo, objet_geo, meta_de, HYPOTHESES, matériaux M).
Tout est calculé d'après le plan JSON ; les profils sont des sections réelles (de 2 cm à 45 cm) extrudées le long d'une droite
(entablements, parapets, murs) ou balayées le long d'une courbe posée sur la voûte (nervures, archivoltes, encadrements).
Références (jamais en texture) : photos du dossier et photo de l'utilisateur des galeries (denticules très marquées au-dessus
des colonnes hautes et au sommet du parapet, bandeaux superposés, chapiteaux ioniques, plafond des galeries à poutres et médaillons).

Chaque objet reste sous 20000 faces (blender/export_unreal.py : au-delà il passe dans le groupe « statues », sans collision fine).
"""
import math

import bmesh
import numpy as np
from mathutils import Vector

EMB = 0.03          # profondeur de l'encastrement derrière la surface (pas de faces coplanaires, pas de jour)


# ------------------------------------------------------------------ profils extrudés en ligne droite
def extruder_y(G, profil, y0, y1, x_base, s, m=0):
    """Profil [(d, z)] du bas vers le haut (d = saillie vers la nef, loin du mur) extrudé selon Y ; le polygone se referme à d = -EMB.
    x = s * (x_base - d) : s = +1 côté droit (x > 0), -1 côté gauche."""
    G.m = m
    pts = [(-EMB, profil[0][1])] + list(profil) + [(-EMB, profil[-1][1])]
    G.prisme([(s * (x_base - d), z) for d, z in pts], y0, y1, "Y")


def extruder_x(G, profil, x0, x1, y_base, sens, m=0):
    """Même chose pour une saillie selon Y (poutres, corniches des murs de fond) : y = y_base + sens * d."""
    G.m = m
    pts = [(-EMB, profil[0][1])] + list(profil) + [(-EMB, profil[-1][1])]
    G.prisme([(y_base + sens * d, z) for d, z in pts], x0, x1, "X")


def denticules(G, x_base, s, d0, d1, z0, z1, y0, y1, larg=0.11, pas=0.2, m=0):
    """Rangée de denticules : blocs de larg x (d1 - d0) x (z1 - z0), un tous les `pas` le long de Y."""
    G.m = m
    n = int((y1 - y0) / pas)
    for k in range(n):
        ya = y0 + 0.5 * (y1 - y0 - n * pas) + pas * k + (pas - larg) / 2
        G.boite(s * (x_base - d0), s * (x_base - d1), ya, ya + larg, z0, z1)


def filet(G, x_base, s, d_loc, z0, z1, y0, y1, ep=0.012, m=1):
    """Filet (bande dorée) posé sur un profil : affleure d_loc, dépasse de `ep`."""
    G.m = m
    G.boite(s * (x_base - d_loc - ep), s * (x_base - d_loc + 0.02), y0, y1, z0, z1)


# ------------------------------------------------------------------ balayage le long d'un chemin 3D
def balayer(G, chemin, normales, profil, ferme=False, m=0):
    """Profil [(s, d)] (s latéral, d vers la pièce, polygone fermé) balayé le long de `chemin` (points) ; normales : vecteur unitaire de
    chaque point, orienté vers la pièce. Le profil doit descendre à d = -EMB pour s'encastrer dans la surface."""
    n = len(chemin)
    anneaux = []
    for i in range(n):
        if ferme:
            t = chemin[(i + 1) % n] - chemin[i - 1]
        else:
            t = chemin[min(i + 1, n - 1)] - chemin[max(i - 1, 0)]
        t = t.normalized()
        nn = Vector(normales[i])
        nn = (nn - t * nn.dot(t)).normalized()
        sv = t.cross(nn).normalized()
        anneaux.append([G.bm.verts.new(G._p(*(chemin[i] + sv * s_ + nn * d_))) for s_, d_ in profil])
    k_ = len(profil)
    fs = []
    for i in range(n if ferme else n - 1):
        A, B = anneaux[i], anneaux[(i + 1) % n]
        for k in range(k_):
            fs.append(G.bm.faces.new((A[k], A[(k + 1) % k_], B[(k + 1) % k_], B[k])))
    if not ferme:
        fs.append(G.bm.faces.new(list(reversed(anneaux[0]))))
        fs.append(G.bm.faces.new(anneaux[-1]))
    G.m = m
    G._fin(fs)


def sym(moitie, emb=EMB):
    """Profil symétrique fermé à partir de la moitié [(s >= 0, d)] décrite du bord vers l'axe ; encastré à d = -emb."""
    droite = list(moitie)
    gauche = [(-s_, d_) for s_, d_ in reversed(droite)]
    return [(-droite[0][0], -emb)] + gauche + droite + [(droite[0][0], -emb)]


def jonc(w, h, n=6):
    """Demi-rond de largeur w, saillie h."""
    return [(-w / 2, -EMB)] + [(w / 2 * math.cos(math.pi - math.pi * k / n), h * math.sin(math.pi * k / n)) for k in range(n + 1)] + [(w / 2, -EMB)]


# demi-profils (s, d), du bord vers l'axe
BANDEAU = [(0.14, 0.0), (0.14, 0.018), (0.12, 0.034), (0.105, 0.05), (0.09, 0.058), (0.0, 0.058)]          # archivolte de lunette : doucine puis plat
NERVURE = [(0.26, 0.0), (0.26, 0.03), (0.235, 0.05), (0.21, 0.068), (0.19, 0.075), (0.0, 0.075)]           # nervure entre les lunettes
GRAND_ARC = [(0.30, 0.0), (0.30, 0.03), (0.27, 0.05), (0.27, 0.085), (0.22, 0.10), (0.20, 0.12), (0.12, 0.12), (0.10, 0.15), (0.0, 0.15)]


# ------------------------------------------------------------------ la voûte
class Voute:
    """Intrados en demi-ellipse (a, b) au-dessus de zv, abscisse curviligne depuis la clé comme textures_peintes.voute."""

    def __init__(self, a, b, zv):
        self.a, self.b, self.zv = a, b, zv
        th = np.linspace(0, math.pi, 4001)
        ds = np.sqrt((a * np.sin(th)) ** 2 + (b * np.cos(th)) ** 2)
        S = np.concatenate([[0], np.cumsum((ds[1:] + ds[:-1]) / 2 * (th[1] - th[0]))])
        S -= np.interp(math.pi / 2, th, S)
        self.th, self.S = th, S
        self.L = float(-S[0])                    # arc de la clé à la naissance

    def theta_u(self, u):
        """u : abscisse curviligne signée depuis la clé, positive côté x > 0."""
        return float(np.interp(-u, self.S, self.th))

    def u_de_hauteur(self, h):
        """Abscisse (positive) du point de hauteur h au-dessus de la naissance."""
        return -float(np.interp(math.asin(min(1.0, h / self.b)), self.th, self.S))

    def point(self, u, y):
        t = self.theta_u(u)
        return Vector((self.a * math.cos(t), y, self.zv + self.b * math.sin(t))), self.normale(t)

    def normale(self, t):
        return Vector((-math.cos(t) / self.a, 0.0, -math.sin(t) / self.b)).normalized()

    def point_hz(self, y, z, cote):
        """Point de l'intrados à la hauteur z (au-dessus de zv) et à l'abscisse y, du côté `cote` (+1 : x > 0)."""
        st = min(1.0, (z - self.zv) / self.b)
        t = math.asin(st)
        x = self.a * math.cos(t) * cote
        n = Vector((-math.cos(t) / self.a * cote, 0.0, -math.sin(t) / self.b)).normalized()
        return Vector((x, y, z)), n


def chemin_us(V, lst):
    """[(u, y)] -> (points, normales) sur l'intrados."""
    pts, nrm = [], []
    for u, y in lst:
        p, n = V.point(u, y)
        pts.append(p)
        nrm.append(n)
    return pts, nrm


def chemin_plan_y(V, y, n=40, u0=None, u1=None):
    """Arc complet (ou partiel) dans le plan y = cte, de la naissance gauche à la naissance droite."""
    u0 = -V.L if u0 is None else u0
    u1 = V.L if u1 is None else u1
    return chemin_us(V, [(u0 + (u1 - u0) * k / n, y) for k in range(n + 1)])


def chemin_longitudinal(V, u, y0, y1, pas=2.0):
    n = max(1, int((y1 - y0) / pas))
    return chemin_us(V, [(u, y0 + (y1 - y0) * k / n) for k in range(n + 1)])


# ------------------------------------------------------------------ construction
def construire(bc, col, plan, el, M):
    g = plan["parametres_globaux"]
    ys_col = plan["colonnes_y"]                      # 6 ... 52 : axes des colonnes
    y_deb, y_fin = ys_col[0], ys_col[-1]
    xn = g["axe_colonnes_x"]                         # 6,4
    xm = g["mur_exterieur_x"]                        # 12,2
    L = g["longueur_totale_m"]
    zv = g["naissance_voute_m"]
    z_gal = g["sol_galerie_m"]                       # 6,0
    z_plaf = g["plafond_galerie_m"]                  # 12,3
    meta = lambda nom, note: {"source_json": nom, "confiance": "estimé", "note": note}
    eb, eh = el["entablement_bas"], el["entablement_haut"]
    yb0 = eb["instances"][0]["y"] - eb["dimensions"]["profondeur"] / 2         # 5,55
    yb1 = eb["instances"][0]["y"] + eb["dimensions"]["profondeur"] / 2         # 62
    xf = xn - eb["dimensions"]["largeur"] / 2        # 5,95 : face de l'entablement côté nef
    xd = xn + eb["dimensions"]["largeur"] / 2        # 6,85 : face côté galerie / bas-côté
    Mt = [M["entablement"], M["dore"], M["balustre"]]

    # ============ 1. entablement haut (12,3 -> 13,5) : architrave à fasces, frise, corniche à denticules, filets dorés
    z0 = eh["instances"][0]["z"]                    # 12,3
    for s, nom in ((-1, "G"), (1, "D")):
        G = bc.Geo((0, 0, 0))
        prof = [                                    # (saillie vers la nef, z)
            (0.00, z0), (0.035, z0), (0.035, z0 + 0.05), (0.02, z0 + 0.075), (0.0, z0 + 0.10),                      # astragale
            (0.03, z0 + 0.10), (0.03, z0 + 0.25),                                                                    # fasce 1
            (0.06, z0 + 0.25), (0.06, z0 + 0.40),                                                                    # fasce 2 (en saillie)
            (0.09, z0 + 0.40), (0.09, z0 + 0.47), (0.12, z0 + 0.52), (0.12, z0 + 0.56),                              # doucine et couronnement de l'architrave
            (0.02, z0 + 0.56), (0.02, z0 + 0.72),                                                                    # frise, en retrait
            (0.07, z0 + 0.72), (0.07, z0 + 0.77), (0.13, z0 + 0.84), (0.15, z0 + 0.88),                              # lit de la corniche : filet puis talon
            (0.15, z0 + 0.98),                                                                                       # lit des denticules (les blocs sont posés devant)
            (0.17, z0 + 0.98), (0.22, z0 + 1.02), (0.27, z0 + 1.06),                                                 # quart-de-rond sous la corona
            (0.40, z0 + 1.06), (0.40, z0 + 1.13),                                                                    # corona (larmier)
            (0.37, z0 + 1.13), (0.33, z0 + 1.17), (0.33, z0 + 1.20),                                                 # cymaise
            (0.0, z0 + 1.20),
        ]
        extruder_y(G, prof, yb0, yb1, xf, s)
        denticules(G, xf, s, 0.15, 0.225, z0 + 0.86, z0 + 0.98, yb0, yb1, larg=0.11, pas=0.21)
        filet(G, xf, s, 0.12, z0 + 0.52, z0 + 0.56, yb0, yb1)                 # filet doré au sommet de l'architrave
        filet(G, xf, s, 0.33, z0 + 1.17, z0 + 1.20, yb0, yb1)                 # bandeau doré de la cymaise
        bc.objet_geo(col, f"COQ_moulures_entablement_haut_{nom}", G, Mt, meta("entablement_haut",
                     "architrave a fasces, frise, corniche a denticules et filets dores (photo de l'utilisateur, galeries)"))

    # ============ 2. entablement bas (4,5 -> 6,0) et parapet de la galerie (6,0 -> 7,0)
    zb = eb["instances"][0]["z"]                    # 4,5
    xp = xn - el["galeries_balustrade"]["dimensions"]["largeur"] / 2           # 6,05 : face du parapet côté nef
    ygb = el["galeries_balustrade"]["instances"][0]["y"]
    ygl = el["galeries_balustrade"]["dimensions"]["profondeur"]
    yp0, yp1 = ygb - ygl / 2, ygb + ygl / 2         # 6 -> 52
    for s, nom in ((-1, "G"), (1, "D")):
        G = bc.Geo((0, 0, 0))
        # face côté nef : architrave à fasces, frise, corniche à denticules sous le parapet
        prof = [
            (0.0, zb), (0.04, zb), (0.04, zb + 0.04), (0.025, zb + 0.07), (0.0, zb + 0.09),                            # astragale
            (0.03, zb + 0.09), (0.03, zb + 0.45),                                                                    # fasce 1
            (0.055, zb + 0.45), (0.055, zb + 0.75),                                                                  # fasce 2
            (0.08, zb + 0.75), (0.08, zb + 0.81), (0.105, zb + 0.86), (0.105, zb + 0.90),                            # doucine
            (0.01, zb + 0.90), (0.01, zb + 1.05),                                                                    # frise
            (0.06, zb + 1.05), (0.06, zb + 1.09), (0.11, zb + 1.14), (0.13, zb + 1.17),                              # talon du lit
            (0.13, zb + 1.27),                                                                                       # lit des denticules
            (0.15, zb + 1.27), (0.19, zb + 1.31), (0.24, zb + 1.33),                                                 # quart-de-rond
            (0.24, zb + 1.43), (0.21, zb + 1.43), (0.21, zb + 1.46), (0.19, zb + 1.50),                              # corona et cymaise
            (0.0, zb + 1.50),
        ]
        extruder_y(G, prof, yb0, yb1, xf, s, 0)
        denticules(G, xf, s, 0.13, 0.20, zb + 1.15, zb + 1.27, yb0, yb1, larg=0.10, pas=0.19)
        filet(G, xf, s, 0.105, zb + 0.86, zb + 0.90, yb0, yb1)
        filet(G, xf, s, 0.19, zb + 1.46, zb + 1.50, yb0, yb1)
        # face côté bas-côté (vue depuis le bas-côté, sous le plancher de la galerie, 4,5 -> 5,6) : architrave et petite corniche
        z_pl = el["galeries_plancher"]["instances"][0]["z"]       # 5,6 : dessous du plancher
        prof2 = [
            (0.0, zb), (0.03, zb), (0.03, zb + 0.04), (0.015, zb + 0.07), (0.0, zb + 0.09),
            (0.025, zb + 0.09), (0.025, zb + 0.44), (0.05, zb + 0.44), (0.05, zb + 0.70),
            (0.075, zb + 0.70), (0.075, zb + 0.76), (0.1, zb + 0.81), (0.1, zb + 0.85),
            (0.0, zb + 0.85), (0.0, zb + 0.9),
            (0.08, zb + 0.9), (0.1, zb + 0.96), (0.14, zb + 1.0), (0.14, zb + 1.08),
            (0.17, zb + 1.08), (0.17, z_pl), (0.0, z_pl),
        ]
        extruder_y(G, prof2, yb0, yb1, -xd, -s, 0)
        denticules(G, -xd, -s, 0.14, 0.2, zb + 0.96, zb + 1.08, yb0, yb1, larg=0.09, pas=0.17)
        # parapet : socle mouluré, panneaux à encadrements, corniche à denticules, plinthe côté galerie
        profs = [
            (0.0, z_gal), (0.055, z_gal), (0.055, z_gal + 0.05), (0.04, z_gal + 0.09), (0.03, z_gal + 0.13),
            (0.015, z_gal + 0.17), (0.0, z_gal + 0.2),
        ]
        extruder_y(G, profs, yp0, yp1, xp, s, 2)
        profc = [
            (0.0, z_gal + 0.70), (0.035, z_gal + 0.70), (0.035, z_gal + 0.735), (0.055, z_gal + 0.77), (0.07, z_gal + 0.79),
            (0.07, z_gal + 0.85),                                                                                    # lit des denticules
            (0.085, z_gal + 0.85), (0.11, z_gal + 0.87), (0.135, z_gal + 0.89),
            (0.19, z_gal + 0.89), (0.19, z_gal + 0.95), (0.17, z_gal + 0.95), (0.15, z_gal + 0.98), (0.0, z_gal + 1.0),
        ]
        extruder_y(G, profc, yp0, yp1, xp, s, 2)
        denticules(G, xp, s, 0.07, 0.125, z_gal + 0.79, z_gal + 0.86, yp0, yp1, larg=0.08, pas=0.15, m=2)
        filet(G, xp, s, 0.19, z_gal + 0.92, z_gal + 0.95, yp0, yp1, m=1)
        # côté galerie : couronnement simple (talon et filet)
        xq = xn + el["galeries_balustrade"]["dimensions"]["largeur"] / 2   # 6,75
        extruder_y(G, [(0.0, z_gal + 0.78), (0.03, z_gal + 0.78), (0.06, z_gal + 0.85), (0.09, z_gal + 0.9), (0.09, z_gal + 0.96), (0.0, z_gal + 1.0)],
                   yp0, yp1, -xq, -s, 2)
        for ya, yb_ in zip(ys_col, ys_col[1:]):                                # panneaux entre les colonnes
            ya_, yb2 = ya + 0.62, yb_ - 0.62
            zb_, zh_ = z_gal + 0.28, z_gal + 0.64
            G.m = 2
            G.boite(s * (xp + EMB), s * (xp - 0.012), ya_, yb2, zb_, zh_)       # champ du panneau, en léger relief
            for (ya2, yb3, za2, zb2, d) in ((ya_ - 0.06, yb2 + 0.06, zb_ - 0.06, zb_, 0.03), (ya_ - 0.06, yb2 + 0.06, zh_, zh_ + 0.06, 0.03)):
                G.boite(s * (xp + EMB), s * (xp - d), ya2, yb3, za2, zb2)      # traverses de l'encadrement
            for (ya2, yb3) in ((ya_ - 0.06, ya_), (yb2, yb2 + 0.06)):
                G.boite(s * (xp + EMB), s * (xp - 0.03), ya2, yb3, zb_ - 0.06, zh_ + 0.06)
            for (ya2, yb3, za2, zb2) in ((ya_ - 0.01, yb2 + 0.01, zb_ + 0.0, zb_ + 0.02), (ya_ - 0.01, yb2 + 0.01, zh_ - 0.02, zh_)):
                G.m = 1
                G.boite(s * (xp - 0.03), s * (xp - 0.036), ya2, yb3, za2, zb2)  # filet doré intérieur
                G.m = 2
        bc.objet_geo(col, f"COQ_moulures_galerie_{nom}", G, Mt, meta("galeries_balustrade",
                     "entablement bas a denticules, socle, panneaux et corniche a denticules du parapet (photo de l'utilisateur)"))
    voute(bc, col, plan, el, M, Mt)
    galeries(bc, col, plan, el, M)
    murs(bc, col, plan, el, M)
    return col


# ------------------------------------------------------------------ voûte : nervures, archivoltes, encadrements
def voute(bc, col, plan, el, M, Mt):
    vo, lu = el["voute_berceau"], el["lunettes"]
    a, b = vo["dimensions"]["largeur"] / 2, vo["dimensions"]["hauteur"]
    zv = vo["position"]["z"]
    y0 = vo["position"]["y"] - vo["dimensions"]["profondeur"] / 2         # 6
    y1 = vo["position"]["y"] + vo["dimensions"]["profondeur"] / 2         # 62
    hw, mt = lu["profil"]["demi_ouverture_m"], lu["profil"]["montee_m"]
    ys_col = plan["colonnes_y"]
    ys_l = sorted({q["y"] for q in lu["instances"]})
    V = Voute(a, b, zv)
    mats = [M["stuc"], M["dore"], M["stuc"]]
    meta = {"source_json": "voute_berceau", "confiance": "estimé"}

    def objet(nom, G, note):
        return bc.objet_geo(col, nom, G, mats, {**meta, "note": note})

    # --- archivoltes des lunettes (suivent l'arête où la lunette perce la voûte) ; liseré doré côté ouverture
    for cote, nom in ((-1, "G"), (1, "D")):
        G = bc.Geo((0, 0, 0))
        for yl in ys_l:
            for off, prof, m in ((0.19, sym(BANDEAU), 0), (0.03, jonc(0.045, 0.03, 4), 1)):
                pts, nrm = [], []
                for k in range(0, 33):
                    f = math.pi * k / 32
                    y = yl + (hw + off) * math.cos(f)
                    z = zv + (mt + off) * math.sin(f)
                    if k == 0 or k == 32:
                        z = zv + 0.0
                    p, n = V.point_hz(y, max(z, zv), cote)
                    pts.append(p)
                    nrm.append(n)
                balayer(G, pts, nrm, prof, m=m)
        objet(f"COQ_moulures_voute_lunettes_{nom}", G, "archivoltes des lunettes (doucine et plat, liseré doré) : encadrements photo de l'utilisateur")

    # --- nervures entre les lunettes (au droit des colonnes) : de la naissance au bandeau longitudinal
    u_haut = V.u_de_hauteur(mt)
    G = bc.Geo((0, 0, 0))
    for yc in ys_col[1:-1]:
        for sg in (-1, 1):
            u0, u1 = sg * V.L, sg * u_haut
            n = 14
            lst = [(u0 + (u1 - u0) * k / n, yc) for k in range(n + 1)]
            pts, nrm = chemin_us(V, lst)
            balayer(G, pts, nrm, sym(NERVURE), m=0)
    objet("COQ_moulures_voute_nervures", G, "nervures au droit des colonnes, de la naissance au bandeau des lunettes")

    # --- bandeaux longitudinaux au niveau du haut des lunettes (bords du bandeau peint), et arcs doubleaux
    u_l = V.u_de_hauteur(mt + 0.45)
    G = bc.Geo((0, 0, 0))
    ya, yb = y0 + 0.4, ys_col[-1] - 0.1
    for sg in (-1, 1):
        for du, w, h, m in ((0.0, 0.09, 0.055, 0), (0.45, 0.09, 0.055, 0), (0.225, 0.035, 0.02, 1)):
            # u mesuré depuis la clé : le bandeau peint va de s_l à s_l + 0,45 vers la naissance
            pts, nrm = chemin_longitudinal(V, sg * (u_l + du), ya, yb, pas=3.0)
            balayer(G, pts, nrm, jonc(w, h, 5), m=m)
    # arc SANCTUS (y = 52) : deux joncs aux bords du bandeau peint (le texte reste visible), filets dorés
    for dy, w, h, m in ((-0.43, 0.10, 0.055, 0), (0.43, 0.10, 0.055, 0), (-0.34, 0.035, 0.02, 1), (0.34, 0.035, 0.02, 1)):
        pts, nrm = chemin_plan_y(V, ys_col[-1] + dy, 48)
        balayer(G, pts, nrm, jonc(w, h, 5), m=m)
    objet("COQ_moulures_voute_bandeaux", G, "bords des bandeaux longitudinaux et de l'arc SANCTUS (joncs et filets dores)")

    # --- grands arcs de tête : côté chœur (autour de la fresque de la croisade) et côté tribune
    G = bc.Geo((0, 0, 0))
    for yy, sens in ((y1 - 0.36, 1), (y0 + 0.36, -1)):
        pts, nrm = chemin_plan_y(V, yy, 56)
        balayer(G, pts, nrm, sym(GRAND_ARC), m=0)
        pts, nrm = chemin_plan_y(V, yy - sens * 0.33, 56)
        balayer(G, pts, nrm, jonc(0.05, 0.04, 4), m=1)
    objet("COQ_moulures_voute_grands_arcs", G, "archivoltes des arcs de tete de la voute (chevet et tribune)")

    # --- encadrements des panneaux peints : rectangles entre les lunettes et quadrilobe du médaillon central
    ym = el["medaillon_central"]["position"]["y"]
    rm = el["medaillon_central"]["dimensions"]["largeur"] / 2
    G = bc.Geo((0, 0, 0))
    for yb_ in ys_l:
        if abs(yb_ - ym) < 5.5:
            continue
        ca, cb = 3.4, 2.25
        # contour du cadre peint : lignes à |u| = 3,4 et à y = yb +- 2,25 ; chemin fermé de coins arrondis
        lst = []
        n_u, n_y = 8, 8
        for k in range(n_y + 1):                                   # côté u > 0, de y - cb à y + cb
            lst.append((ca, yb_ - cb + 2 * cb * k / n_y))
        for k in range(1, n_u + 1):                                # arête haute (y + cb), de u = +ca à u = -ca
            lst.append((ca - 2 * ca * k / n_u, yb_ + cb))
        for k in range(1, n_y + 1):
            lst.append((-ca, yb_ + cb - 2 * cb * k / n_y))
        for k in range(1, n_u):
            lst.append((-ca + 2 * ca * k / n_u, yb_ - cb))
        pts, nrm = chemin_us(V, lst)
        balayer(G, pts, nrm, jonc(0.07, 0.04, 4), ferme=True, m=1)
        lst2 = [(u * (ca - 0.09) / ca, yb_ + (y - yb_) * (cb - 0.09) / cb) for u, y in lst]
        pts, nrm = chemin_us(V, lst2)
        balayer(G, pts, nrm, jonc(0.03, 0.025, 4), ferme=True, m=0)
    lst, lst2 = [], []
    for k in range(80):
        f = 2 * math.pi * k / 80
        r2 = 1.04 + 0.13 * math.cos(4 * f)
        r_ = math.sqrt(r2)
        lst.append((1.15 * rm * r_ * math.cos(f) * 1.0, ym + 1.5 * rm * r_ * math.sin(f)))
        lst2.append((1.15 * rm * (r_ + 0.07) * math.cos(f), ym + 1.5 * rm * (r_ + 0.07) * math.sin(f)))
    pts, nrm = chemin_us(V, lst)
    balayer(G, pts, nrm, jonc(0.08, 0.05, 5), ferme=True, m=1)
    pts, nrm = chemin_us(V, lst2)
    balayer(G, pts, nrm, jonc(0.12, 0.04, 5), ferme=True, m=0)
    objet("COQ_moulures_voute_cadres", G, "encadrements des panneaux et du medaillon central (jonc dore, jonc creme)")


# ------------------------------------------------------------------ plafonds des galeries et des bas-côtés : poutres et médaillons
def galeries(bc, col, plan, el, M):
    g = plan["parametres_globaux"]
    ys_col = plan["colonnes_y"]
    xn, xm = g["axe_colonnes_x"], g["mur_exterieur_x"]
    xd = xn + el["entablement_bas"]["dimensions"]["largeur"] / 2         # 6,85
    niveaux = (("galerie", g["plafond_galerie_m"]), ("bascote", el["galeries_plancher"]["instances"][0]["z"]))
    for s, nom in ((-1, "G"), (1, "D")):
        for niv, zc in niveaux:
            G = bc.Geo((0, 0, 0))
            for yc in ys_col[:-1] + [ys_col[-1]]:
                u = [(-0.22, zc + EMB), (-0.22, zc - 0.09), (-0.19, zc - 0.12), (-0.19, zc - 0.22), (-0.15, zc - 0.26),
                     (0.15, zc - 0.26), (0.19, zc - 0.22), (0.19, zc - 0.12), (0.22, zc - 0.09), (0.22, zc + EMB)]
                G.m = 0
                G.prisme([(yc + a_, z) for a_, z in u], s * xd, s * (xm - 0.02), "X")
                G.m = 1
                G.prisme([(yc + a_, z) for a_, z in ((-0.03, zc - 0.26 - 0.012), (0.03, zc - 0.26 - 0.012), (0.03, zc - 0.26), (-0.03, zc - 0.26))],
                         s * (xd + 0.05), s * (xm - 0.07), "X")
            xc = s * (xd + xm) / 2
            for ya, yb in zip(ys_col, ys_col[1:]):                      # médaillon rond de chaque travée : deux joncs
                ymid = (ya + yb) / 2
                for r_, prof, m in ((0.52, jonc(0.07, 0.05, 5), 1), (0.62, jonc(0.12, 0.035, 5), 0)):
                    pts = [Vector((xc + r_ * math.cos(2 * math.pi * k / 40), ymid + r_ * math.sin(2 * math.pi * k / 40), zc)) for k in range(40)]
                    nrm = [Vector((0, 0, -1))] * 40
                    balayer(G, pts, nrm, prof, ferme=True, m=m)
            bc.objet_geo(col, f"COQ_moulures_plafond_{niv}_{nom}", G, [M["plafond"], M["dore"]],
                         {"source_json": "galeries_plafond", "confiance": "estimé",
                          "note": "poutres moulurees a chaque colonne et medaillons ronds de chaque travee (plafond des galeries, photo de l'utilisateur)"})


# ------------------------------------------------------------------ murs extérieurs : corniches, plinthes, pilastres, encadrements des baies
def murs(bc, col, plan, el, M):
    g = plan["parametres_globaux"]
    ys_col = plan["colonnes_y"]
    xm = g["mur_exterieur_x"]
    z_pl = el["galeries_plancher"]["instances"][0]["z"]       # 5,6
    z_pg = g["plafond_galerie_m"]                             # 12,3
    L = g["longueur_totale_m"]
    H = bc.HYPOTHESES
    larg = H["cadre_vitrail"]
    Mm = [M["balustre"], M["dore"], M["balustre"]]
    vl, vg = el["vitraux_lateraux"], el["vitraux_galeries"]
    for s, nom in ((-1, "G"), (1, "D")):
        G = bc.Geo((0, 0, 0))
        # bas-côté : les baies montent presque au plafond (5,1 m sur 5,6) : seulement un cavet de couronnement
        pa = [(0.0, z_pl - 0.14), (0.03, z_pl - 0.14), (0.03, z_pl - 0.11), (0.06, z_pl - 0.07), (0.09, z_pl - 0.03), (0.10, z_pl - 0.01), (0.10, z_pl), (0.0, z_pl)]
        extruder_y(G, pa, 0.0, L, xm, s, 0)
        # corniche du niveau des galeries (sous le plafond)
        c = z_pg
        pg = [(0.0, c - 0.62), (0.05, c - 0.62), (0.05, c - 0.56), (0.08, c - 0.51), (0.08, c - 0.40), (0.11, c - 0.40), (0.13, c - 0.36),
              (0.13, c - 0.22), (0.16, c - 0.22), (0.23, c - 0.16), (0.30, c - 0.12), (0.30, c), (0.0, c)]
        extruder_y(G, pg, 0.0, L, xm, s, 0)
        denticules(G, xm, s, 0.13, 0.19, c - 0.34, c - 0.22, 0.0, L, larg=0.08, pas=0.15, m=0)
        # plinthe des murs des galeries
        z6 = g["sol_galerie_m"]
        extruder_y(G, [(0.0, z6), (0.05, z6), (0.05, z6 + 0.06), (0.035, z6 + 0.12), (0.03, z6 + 0.17), (0.0, z6 + 0.2)], 0.0, L, xm, s, 0)
        # pilastres du bas-côté, au droit des colonnes (chapiteau toscan doré comme celui des colonnes)
        for yc in ys_col:
            if yc in (6.0, 11.75) or (s > 0 and yc == 52.0 and False):
                continue
            for (w_, d_, za, zb_, m) in ((0.34, 0.17, 0.15, 0.42, 0), (0.30, 0.145, 0.42, 0.52, 0), (0.25, 0.12, 0.52, 3.98, 0),
                                         (0.26, 0.125, 3.98, 4.06, 0), (0.28, 0.15, 4.06, 4.14, 1), (0.31, 0.18, 4.14, 4.26, 1),
                                         (0.34, 0.20, 4.26, 4.34, 1), (0.37, 0.22, 4.34, 4.5, 0)):
                G.m = m
                G.boite(s * (xm + EMB), s * (xm - d_), yc - w_, yc + w_, za, zb_)
            G.m = 0                                                                         # dosseret jusqu'au plafond : petit entablement
            G.boite(s * (xm + EMB), s * (xm - 0.19), yc - 0.34, yc + 0.34, 4.5, 5.0)
            G.boite(s * (xm + EMB), s * (xm - 0.26), yc - 0.42, yc + 0.42, 5.0, z_pl)
            for dy in (-0.25, 0.25):                                                        # deux cannelures plates en relief sur le fût
                G.m = 0
                G.boite(s * (xm - 0.12), s * (xm - 0.135), yc + dy - 0.03, yc + dy + 0.03, 0.55, 3.95)
        # encadrements des baies : arc, montants, clef (bandeau mouluré autour du chambranle)
        for v, r_dim in ((vl, vl["dimensions"]), (vg, vg["dimensions"])):
            w_, h_ = r_dim["profondeur"], r_dim["hauteur"]
            z0 = v.get("base_z", v["instances"][0]["z"])
            r = w_ / 2
            zc = z0 + h_ - r
            rc = r + larg + 0.095
            for p in v["instances"]:
                if (p["x"] < 0) != (s < 0):
                    continue
                yc = p["y"]
                lst = [(yc - rc, z0 - 0.02 + (zc - z0 + 0.02) * k / 4) for k in range(4)]
                lst += [(yc - rc * math.cos(math.pi * k / 20), zc + rc * math.sin(math.pi * k / 20)) for k in range(21)]
                lst += [(yc + rc, zc - (zc - z0 + 0.02) * k / 4) for k in range(1, 5)]
                pts = [Vector((s * xm, y, z)) for y, z in lst]
                nrm = [Vector((-s, 0, 0))] * len(pts)
                balayer(G, pts, nrm, sym([(0.08, 0.0), (0.08, 0.02), (0.065, 0.045), (0.04, 0.06), (0.0, 0.064)]), m=0)
                G.m = 1
                G.boite(s * (xm + EMB), s * (xm - 0.10), yc - 0.10, yc + 0.10, zc + rc - 0.09, zc + rc + 0.08)     # clef
        bc.objet_geo(col, f"COQ_moulures_murs_{nom}", G, Mm, {"source_json": "mur_exterieur", "confiance": "estimé",
                     "note": "corniches (bas-cote et galerie), plinthe, pilastres aux colonnes, archivoltes des baies"})
