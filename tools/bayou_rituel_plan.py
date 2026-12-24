"""Le rite de l'îlot des tambours (chantier M24, docs/BAYOU.md « Rituel ») : terrain, dégagement et implantation. Python pur, graine propre.

Appelé par bayou_plan.py APRÈS le semis général : le reste du bayou ne bouge pas. Écrit out/bayou/plan/rituel.json, lu par tools/bayou_rituel.py (modèles)
et par le greffon VCBayou (VCRituel.cpp). Repère du plan : mètres, x vers l'est, y vers le nord, eau à z = 0 ; caps en degrés, 0 = est, 90 = nord.
"""
import json
import math
from pathlib import Path

import numpy as np

SORTIE = Path(__file__).resolve().parent.parent / "out" / "bayou" / "plan"
C = (562.0, 546.0)                  # centre de l'îlot
SOL = 0.60                          # dessus de l'îlot, plat
NOM = "L'îlot des tambours"
TEXTE = "Certaines nuits, des tambours répondent aux grenouilles. Approche sans bruit."
BRAS = [(557, 437), (548, 462), (558, 488), (571, 506), (564, 520), (562.5, 527.5)]          # le bras d'eau qui mène à l'îlot, depuis le chenal « travers »
GUE = ((590.0, 423.0), (590.0, 447.0))                                                        # seuil à 65 cm : on passe à pied, la barque aussi
ACCOSTAGE = (562.5, 528.6)


def p(dx, dy, z=SOL):
    return [round(C[0] + dx, 3), round(C[1] + dy, 3), round(z, 3)]


FEU = p(0.0, -1.0)
POTEAU = p(-2.4, 2.6)
AUTEL = p(0.8, 8.6)
MAMBO = p(0.6, 6.5)
VEVE = p(0.1, -8.3)
TAMBOURS = [(-7.6, -0.8), (-7.2, 1.0), (-6.9, -2.6)]


def _bruit_angle(a, graine):
    r = np.random.default_rng(graine)
    return sum(math.sin(k * a + r.uniform(0, 6.3)) * r.uniform(.3, 1.) / k for k in (2, 3, 5, 8)) / 2.0


def terrain(P, B):
    """Îlot, bras d'eau et gué : modifie P.H."""
    X, Y, H = P.X, P.Y, P.H.astype(np.float32).copy()
    f = P.forme
    a = np.arctan2(Y - C[1], X - C[0])
    r = np.random.default_rng(31)
    bord = sum(np.sin(k * a + r.uniform(0, 6.3)) * s for k, s in ((3, .06), (5, .045), (9, .025)))
    e = np.hypot((X - C[0]) / 16.5, (Y - C[1]) / 16.0) + bord
    k = B.pente(e, .80, 1.20)
    ile = SOL * (1 - k) + (-0.55) * k
    H = np.where(e < 1.2, np.maximum(H, ile), H)
    H = np.where(e < .74, SOL, H)                                               # tout à fait plat sous le rite
    # un fossé d'eau libre autour de l'îlot : les radeaux de bougies s'y reflètent
    H = np.where((e > 1.12) & (e < 1.55), np.minimum(H, -0.62), H)
    d = B.distance(B.lisse(BRAS), f)
    k = 1 - B.pente(d, 2.4, 5.0)
    H = H * (1 - k) + np.minimum(H, -1.15) * k
    g = B.distance(np.array(GUE, float), f)
    k = 1 - B.pente(g, 2.0, 4.5)
    H = H * (1 - k) + np.maximum(H, -0.65) * k
    P.H = H.astype(np.float32)


def degage(P, B):
    """Retire et ajoute des plantes autour de l'îlot ; les troncs de la barque suivent."""
    r = np.random.default_rng(58)
    q = B.pas_regulier(B.lisse(BRAS), .5)

    def d_bras(x, y):
        return np.min(np.hypot(x[:, None] - q[None, :, 0], y[:, None] - q[None, :, 1]), axis=1)

    def garde(nom, x, y):
        dx, dy = x - C[0], y - C[1]
        d = np.hypot(dx, dy)
        az = np.degrees(np.arctan2(dy, dx)) % 360
        ok = np.ones(len(x), bool)
        if nom.startswith(("cypres", "chene", "dead_", "tree_", "root_")):
            ok &= d > 19.5
            ok &= ~((az > 38) & (az < 78) & (d < 58))                              # trouée de la lune
            ok &= ~((az > 248) & (az < 292) & (d < 34))                            # l'arrivée en barque
            ok &= d_bras(x, y) > 4.4
        elif nom.startswith(("nenuphar", "jacinthes")):
            ok &= (d > 27) & (d_bras(x, y) > 3.0)
        elif nom.startswith(("roseaux", "iris")):
            ok &= (d > 24) & (d_bras(x, y) > 3.6)
        elif nom.startswith("genou"):
            ok &= (d > 17.5) & (d_bras(x, y) > 3.6)
        else:
            ok &= (d > 13.0) & (d_bras(x, y) > 3.2)
        return ok

    for nom in list(P.semis):
        T = np.concatenate(P.semis[nom])
        ok = garde(nom, T[:, 0], T[:, 1])
        T = T[ok]
        d = np.hypot(T[:, 0] - C[0], T[:, 1] - C[1])
        s = (d < 30) & ~nom.startswith(("nenuphar", "jacinthes"))                     # le pied suit le nouveau sol
        T[s, 2] = np.where(nom.startswith(("cypres",)), np.minimum(0, P.h(T[s, 0], T[s, 1])), P.h(T[s, 0], T[s, 1]))
        P.semis[nom] = [T] if len(T) else []
        if not len(T):
            del P.semis[nom]
    T = []
    for x, y, ray in P.troncs:
        d = np.hypot(x - C[0], y - C[1])
        ok = (d > 19.5) & (d_bras(np.asarray(x, float), np.asarray(y, float)) > 4.4)
        T.append((x[ok], y[ok], np.asarray(ray)[ok]))
    P.troncs = T

    def plante(nom, x, y, z, e, cap):
        P.semis.setdefault(nom, []).append(np.array([[x, y, z, cap, e, 0, 0]], np.float32))

    geants = []
    for k, (az, d, e, nom) in enumerate(((4, 21.5, 1.75, "cypres1"), (27, 23.5, 1.55, "cypres3"), (112, 21.0, 1.85, "cypres3"), (141, 23.0, 1.6, "cypres1"), (167, 20.5, 1.9, "cypres4"),
                                         (197, 22.0, 1.65, "cypres1"), (224, 24.0, 1.7, "cypres3"), (316, 23.0, 1.6, "cypres4"), (343, 20.5, 1.8, "cypres1"))):
        x, y = C[0] + d * math.cos(math.radians(az)), C[1] + d * math.sin(math.radians(az))
        plante(nom, x, y, min(0., float(P.h([x], [y])[0])), e, k * 2.1)
        P.troncs.append((np.array([x]), np.array([y]), np.array([.75 * e])))
        geants.append((x, y, e, az))
    for nom, dx, dy, e, cap in (("chene5", -18.5, 9.5, 1.05, .7), ("chene6", 18.5, 11.0, .95, 3.9)):
        x, y = C[0] + dx, C[1] + dy
        plante(nom, x, y, float(P.h([x], [y])[0]) - .15, e, cap)
        P.troncs.append((np.array([x]), np.array([y]), np.array([.8])))
    # une deuxième enceinte de cyprès : le lieu est clos, on n'en voit pas le dehors
    for k in range(40):
        az, d = k * 9.0 + float(r.uniform(-4, 4)), float(r.uniform(23.5, 36))
        if 40 < az < 76 or 246 < az < 294:
            continue
        x, y = C[0] + d * math.cos(math.radians(az)), C[1] + d * math.sin(math.radians(az))
        e = float(r.uniform(.9, 1.45))
        plante(("cypres5", "cypres1", "cypres2", "cypres3", "cypres4")[k % 5], x, y, min(0., float(P.h([x], [y])[0])), e, float(r.uniform(0, 6.28)))
        P.troncs.append((np.array([x]), np.array([y]), np.array([.6 * e])))
    # la lisière : palmettos et fougères en couronne, roseaux par touffes hors des reflets
    for nom, n, r0, r1, e0, e1 in (("palmetto0", 44, 11.6, 16.0, .8, 1.4), ("palmetto1", 36, 12.0, 16.5, .8, 1.35), ("fougere0", 170, 9.8, 15.5, .55, 1.3), ("fougere1", 140, 9.8, 16., .55, 1.3),
                                   ("roseaux0", 70, 15.5, 19.5, .6, 1.0), ("iris0", 40, 15., 18., .7, 1.0), ("genou1", 16, 17.5, 23, .8, 1.3), ("genou4", 16, 17.5, 23, .8, 1.3)):
        for k in range(n):
            a, d = r.uniform(0, 2 * math.pi), r.uniform(r0, r1)
            az = math.degrees(a) % 360
            if 250 < az < 290:                                  # l'arrivée reste ouverte
                continue
            if nom.startswith("roseaux") and not (130 < az < 215 or az < 35 or az > 335):
                continue
            x, y = C[0] + d * math.cos(a), C[1] + d * math.sin(a)
            h = float(P.h([x], [y])[0])
            plante(nom, x, y, max(-.3, h) - .03, r.uniform(e0, e1), r.uniform(0, 6.28))
    return geants


def implante(P, geants):
    """Positions de tout ce que le greffon pose ou que Blender modèle."""
    r = np.random.default_rng(91)
    h = lambda x, y: float(P.h([x], [y])[0])
    bougies, radeaux = [], []                                    # bougies : x, y, z, taille
    # la rive : on part du centre et on s'arrête à la ligne d'eau
    a = 0.0
    while a < 360:                                               # des groupes de une à sept, avec des vides
        a += float(r.uniform(2.0, 10.5)) if r.random() > .12 else float(r.uniform(12, 24))
        t = math.radians(a)
        if 261 < a % 360 < 279:                                  # l'accostage
            continue
        for d in np.arange(10, 26, .15):
            x, y = C[0] + d * math.cos(t), C[1] + d * math.sin(t)
            if h(x, y) < .07:
                break
        d -= float(r.uniform(0, .9)) ** 2
        x, y = C[0] + d * math.cos(t), C[1] + d * math.sin(t)
        gros = float(r.uniform(.8, 1.5))
        for k in range(int(r.choice([1, 2, 3, 5, 7], p=[.34, .24, .2, .14, .08]))):
            u, v = x + r.normal(0, .17), y + r.normal(0, .17)
            bougies.append((u, v, max(.0, h(u, v)) - .01, gros * r.uniform(.45, 1.15)))
    # radeaux sur l'eau noire
    for k in range(22):
        a = r.uniform(0, 2 * math.pi)
        if k < 6:
            a = math.radians((-118, -104, -96, -82, -70, -58)[k])
        for d in np.arange(12, 30, .15):
            x, y = C[0] + d * math.cos(a), C[1] + d * math.sin(a)
            if h(x, y) < -.12:
                break
        d += r.uniform(.7, 3.6)
        x, y = C[0] + d * math.cos(a), C[1] + d * math.sin(a)
        if abs(x - ACCOSTAGE[0]) < 2.6 and y < C[1] - 10:
            x += 3.2 * (1 if x > ACCOSTAGE[0] else -1)
        cap = r.uniform(0, 360)
        radeaux.append((x, y, 0.0, cap))
        for i in range(int(r.integers(3, 6))):
            bougies.append((x + r.uniform(-.26, .26), y + r.uniform(-.26, .26), .075, r.uniform(.6, 1.1)))
    # le sentier, de l'accostage au vévé, puis en anneau autour de lui
    y = ACCOSTAGE[1] + 2.0
    while y < VEVE[1] - 2.7:
        u = (y - ACCOSTAGE[1]) / (VEVE[1] - ACCOSTAGE[1])
        for s in (-1, 1):
            if r.random() < .14:
                continue
            x = ACCOSTAGE[0] + (VEVE[0] - ACCOSTAGE[0]) * u + s * (.85 + .25 * u) + r.normal(0, .13)
            gros = float(r.uniform(.55, 1.45))
            for k in range(int(r.choice([1, 2, 3], p=[.68, .2, .12]))):
                v, w = x + r.normal(0, .09) * (k > 0), y + r.normal(0, .2)
                bougies.append((v, w, h(v, w), gros * r.uniform(.6, 1.0)))
        y += float(r.uniform(.42, .85))
    a = 0.0
    while a < 2 * math.pi:
        a += float(r.uniform(.09, .40))
        if abs(math.degrees(a) % 360 - 270) < 25:
            continue
        d = 2.65 + r.normal(0, .09)
        for k in range(int(r.choice([1, 2, 3], p=[.7, .2, .1]))):
            bougies.append((VEVE[0] + d * math.cos(a) + r.normal(0, .08) * (k > 0), VEVE[1] + d * math.sin(a) + r.normal(0, .08) * (k > 0), SOL, r.uniform(.5, 1.3)))
    # au pied du poteau et de l'autel
    for k in range(14):
        a = 2 * math.pi * k / 14 + r.uniform(-.1, .1)
        bougies.append((POTEAU[0] + .62 * math.cos(a), POTEAU[1] + .62 * math.sin(a), SOL + .24, r.uniform(.5, 1.0)))
    for k in range(34):                                          # sur l'autel (dessus : 0,92 m) et au sol devant lui
        if k < 16:
            x = AUTEL[0] + r.uniform(-1.15, 1.15)
            y = AUTEL[1] - r.uniform(.30, .46)
            bougies.append((x, y, SOL + .925, r.uniform(.5, 1.1)))
        else:
            x = AUTEL[0] + r.uniform(-1.8, 1.8)
            y = AUTEL[1] - r.uniform(.72, 1.05)
            bougies.append((x, y, SOL, r.uniform(.8, 1.6)))
    # guirlandes de tissus entre les géants, lanternes pendues
    cordes, lanternes = [], []
    pts = {az: (x, y) for x, y, _, az in geants}

    def corde(a, b, za, zb, fleche, nl):
        a, b = np.array([a[0], a[1], za]), np.array([b[0], b[1], zb])
        Q = [list(a + (b - a) * t + np.array([0, 0, -fleche * 4 * t * (1 - t)])) for t in np.linspace(0, 1, 25)]
        cordes.append(Q)
        for i in range(nl):
            t = (i + 1) / (nl + 1) + r.uniform(-.05, .05)
            q = a + (b - a) * t + np.array([0, 0, -fleche * 4 * t * (1 - t)])
            lanternes.append([float(q[0]), float(q[1]), float(q[2]) - r.uniform(.35, .9), float(r.integers(0, 3))])
    corde(pts[167], pts[112], 6.3, 6.8, 1.6, 2)
    corde(pts[112], pts[27], 7.4, 6.8, 1.8, 2)
    corde(pts[197], pts[167], 5.6, 6.0, 1.2, 1)
    corde(pts[4], pts[343], 5.8, 5.4, 1.2, 1)
    corde(pts[197], pts[141], 6.4, 7.0, 1.3, 1)
    corde(pts[316], pts[343], 5.4, 5.8, 1.1, 1)
    danseurs = []
    noms = [("Female_Adult_02", 1), ("Male_Adult_13", 0), ("Female_Adult_04", 1), ("Female_Adult_11", 0), ("Male_Adult_15", 0), ("Female_Adult_03", 0),
            ("Female_Adult_09", 0), ("Male_Adult_01", 0), ("Female_Adult_12", 0), ("Female_Adult_14", 1), ("Male_Adult_06", 0), ("Female_Adult_15", 1)]
    for k, (nom, var) in enumerate(noms):
        danseurs.append(dict(nom=nom, variante=var, angle=360 * k / len(noms) + float(r.uniform(-6, 6)), rayon=4.0 + float(r.uniform(-.25, .25)) + (.7 if k % 3 == 1 else 0),
                             clip=("danse_2", "danse_1", "danse_3")[(k * 2 + k // 3) % 3], temps=int(r.integers(0, 24))))
    tambourinaires = [dict(nom=n, variante=int(n == "Male_Adult_04"), p=p(dx, dy), cap=math.degrees(math.atan2(FEU[1] - C[1] - dy, FEU[0] - C[0] - dx)), temps=t) for (n, dx, dy), t in
                      zip((("Male_Adult_20", *TAMBOURS[0]), ("Male_Adult_14", *TAMBOURS[1]), ("Male_Adult_04", *TAMBOURS[2])), (0, 8, 16))]
    bancs = [p(7.4, -2.0) + [100.], p(6.6, 3.6) + [62.], p(-8.9, -.8) + [88.]]          # x, y, z, cap de la longueur
    PASS = SORTIE.parent.parent / "vieux_carre" / "passants" / "passants.json"
    G = {(v["personnage"], v["variante"]): v for v in json.load(open(PASS, encoding="utf-8"))["personnages"]}
    mambo = dict(nom="Female_Adult_07", variante=1, p=MAMBO, cap=-90.0)
    for d in danseurs + tambourinaires + [mambo]:
        v = G[(d["nom"], d["variante"])]
        d.update(sexe=v["sexe"], teint=v["teint"], echelle=v["echelle"])
    return dict(centre=list(C), sol=SOL, geants=[[round(float(v), 3) for v in g] for g in geants], feu=FEU, poteau=POTEAU, autel=AUTEL, veve=VEVE, accostage=list(ACCOSTAGE),
                mambo=mambo,
                danseurs=danseurs, tambourinaires=tambourinaires, bancs=bancs,
                bougies=[[round(float(v), 3) for v in b] for b in bougies], radeaux=[[round(float(v), 3) for v in q] for q in radeaux],
                cordes=[[[round(float(v), 3) for v in q] for q in c] for c in cordes], lanternes=[[round(v, 3) for v in q] for q in lanternes])


def applique(P, B):
    """P : bayou_plan.Plan après seme() ; B : le module bayou_plan."""
    H0, d0 = P.H.copy(), P.d_chenal
    terrain(P, B)
    geants = degage(P, B)
    R = implante(P, geants)
    B.CHENAUX.append(("rite", 2.4, -1.15, BRAS))
    B.LIEUX.append((NOM, (C[0], C[1] - 9), 90, "barque", TEXTE))
    betes0 = P.betes

    def betes():                                                 # les bêtes se tirent sur l'ancien terrain (rien ne bouge ailleurs), aucune près du rite
        H1 = P.H
        P.H = H0
        L = betes0()
        P.H = H1
        return [b for b in L if math.hypot(b["p"][0] - C[0], b["p"][1] - C[1]) > 34 and math.hypot(b["p"][0] - 590, b["p"][1] - 435) > 6]
    P.betes = betes
    SORTIE.mkdir(parents=True, exist_ok=True)
    json.dump(R, open(SORTIE / "rituel.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(f"rite : {len(R['bougies'])} bougies, {len(R['radeaux'])} radeaux, {len(R['lanternes'])} lanternes, {len(R['danseurs'])} danseurs")
    return R
