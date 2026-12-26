"""Zone montagneuse : ce que le greffon VCMontagne pose en plus des semis (bâtiments, ponts, clôtures, gens, bêtes, sons, lampes, lieux, passages)
et les vues d'essai numérotées (Data/montagne/vues.json). Appelé par tools/montagne_plan.py."""
import json
import math
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parent.parent / "unreal" / "VieuxCarre" / "Data" / "montagne"

# repère de la cabane visitable (tools/montagne_batis.py) : façade et porte vers -y avant rotation
CABANE_CAP = math.radians(122)          # la façade regarde le lac (est-nord-est)


def tourne(o, cap, x, y):
    c, s = math.cos(cap), math.sin(cap)
    return (o[0] + c * x - s * y, o[1] + s * x + c * y)


def decor(pres, zb, sentiers, ponts, torrent, ruisseau_bas, LIEUX, CHUTE, BELVEDERE, marches=()):
    h = lambda x, y: float(pres.lire(x, y))
    copies, boites, lampes, sons, gens, marcheurs, betes, lieux = {}, [], [], [], [], [], [], []

    def pose(nom, x, y, z=None, cap=0.0, ech=1.0, ex=1.0):
        copies.setdefault(nom, []).append([round(x, 2), round(y, 2), round(h(x, y) if z is None else z, 3), round(cap, 4), round(ech, 3), round(ex, 3)])

    def local(o, cap, x, y, z=0.0):
        X, Y = tourne(o, cap, x, y)
        return [round(X, 2), round(Y, 2), round(o[2] + z, 3)]

    # ---------------- la cabane du trappeur (on y entre), les deux autres, le moulin, la chapelle
    cab = (*LIEUX["cabane"], zb["cabane"] + 0.05)
    pose("mt_cabane", cab[0], cab[1], cab[2], CABANE_CAP)
    pose("mt_flammes", cab[0], cab[1], cab[2], CABANE_CAP)
    for dx, dy, z, w, t, r, g in ((-1.95, 0.9, 1.0, 8.0, 2500, 9, "toujours"), (0.9, -0.55, 1.5, 3.0, 3100, 7, "toujours"), (1.6, 1.5, 2.1, 1.5, 3200, 6, ""),
                                  (0.0, 0.0, 2.2, 1.4, 6500, 7, "jour"), (-0.9, -3.4, 2.1, 2.5, 2800, 8, "")):
        lampes.append(dict(p=local(cab, CABANE_CAP, dx, dy, z), w=w, t=t, r=r, g=g))
    feu = local(cab, CABANE_CAP, -2.25, 0.85, 0.35)
    sons.append(dict(nom="mt_feu", p=feu, vol=0.8, rayon=1.0, portee=9, quand=""))
    for nom, cap, nm in (("cabane2", math.radians(-35), "mt_cabane_b"), ("cabane3", math.radians(160), "mt_cabane_c")):
        o = (*LIEUX[nom], zb[nom] + 0.05)
        pose(nm, o[0], o[1], o[2], cap)
        lampes.append(dict(p=local(o, cap, 0.0, -2.9, 2.1), w=2.5, t=2700, r=8, g=""))
    mo = (*LIEUX["moulin"], zb["moulin"] + 0.05)
    # le torrent file vers l'est au nord du moulin : la roue trempe dedans, la porte regarde l'aval, le bief vient de l'amont (ouest)
    cap_mo = math.pi / 2
    pose("mt_moulin", mo[0], mo[1], mo[2], cap_mo)
    pose("mt_flume_eau", mo[0], mo[1], mo[2], cap_mo)
    roue = local(mo, cap_mo, 4.9, 0.0, 0.65)
    from montagne_plan import BARRAGE          # le seuil
    bx_, by_, am_, av_ = (BARRAGE[k] for k in ("x", "y", "amont", "aval"))
    pose("mt_barrage", bx_, by_, av_, 0.0)
    boites.append([bx_ - 0.3, by_, av_ + 1.4, 0.9, 6.6, 1.6, 0.0])
    sons.append(dict(nom="mt_chute", p=[bx_ + 1.0, by_, av_ + 1.0], vol=0.55, rayon=4.0, portee=70, quand=""))
    lampes.append(dict(p=local(mo, cap_mo, 0.0, -3.6, 2.4), w=3.0, t=2200, r=10, g=""))
    sons.append(dict(nom="mt_roue", p=roue, vol=0.7, rayon=2.0, portee=30, quand=""))
    # la cour n'est pas balayée : cailloux, touffes, feuilles, sauf devant la porte et sur les sentiers ; des pierres moussues autour du bassin
    alea_m = np.random.default_rng(44)
    sent_ = np.concatenate(list(sentiers.values()))
    cm, sm = math.cos(cap_mo), math.sin(cap_mo)
    for _ in range(1100):
        d, a_ = 3.6 + 13.0 * alea_m.random() ** 0.85, alea_m.uniform(0, 6.283)
        x, y = mo[0] + d * math.cos(a_), mo[1] + d * math.sin(a_)
        lx_, ly_ = (x - mo[0]) * cm + (y - mo[1]) * sm, -(x - mo[0]) * sm + (y - mo[1]) * cm
        if (abs(lx_) < 4.4 and abs(ly_) < 3.6) or (abs(lx_) < 2.2 and -8.0 < ly_ < 0) or lx_ > 4.2 or np.hypot(sent_[:, 0] - x, sent_[:, 1] - y).min() < 0.9:
            continue
        u = alea_m.random()
        if u < 0.34:
            pose(("mt_caillou_c", "mt_caillou_c", "mt_galet", "mt_caillou_a")[int(alea_m.integers(4))], x, y, h(x, y) - 0.02, alea_m.uniform(0, 6.28), alea_m.uniform(0.15, 0.6))
        elif u < 0.56:
            pose("mt_feuilles_mortes", x, y, h(x, y) + 0.01, alea_m.uniform(0, 6.28), alea_m.uniform(0.5, 1.2))
        elif d > 6.0:
            pose(("mt_touffe", "mt_touffe", "mt_herbe_seche", "mt_herbe_pre")[int(alea_m.integers(4))], x, y, h(x, y) - 0.05, alea_m.uniform(0, 6.28), alea_m.uniform(0.4, 0.95))
    for _ in range(60):          # la berge devant la roue : pierres moussues, joncs
        x, y = tourne(mo[:2], cap_mo, float(alea_m.uniform(3.6, 4.6)), float(alea_m.uniform(-9.0, 8.0)))
        u = alea_m.random()
        if u < 0.4:
            d = alea_m.uniform(0.3, 0.8)
            pose(f"mt_rocm_{'abc'[int(alea_m.integers(3))]}", x, y, h(x, y) - d * 0.35, alea_m.uniform(0, 6.28), d)
        else:
            pose(("mt_fougere_a", "mt_touffe", "mt_jonc", "mt_jonc")[int(alea_m.integers(4))], x, y, h(x, y) - 0.05, alea_m.uniform(0, 6.28), alea_m.uniform(0.6, 1.1))
    ch = (*LIEUX["chapelle"], zb["chapelle"] + 0.05)
    cap_ch = math.radians(12)
    pose("mt_chapelle", ch[0], ch[1], ch[2], cap_ch)
    lampes.append(dict(p=local(ch, cap_ch, 0.0, -5.6, 2.6), w=3.0, t=2800, r=10, g=""))
    lampes.append(dict(p=local(ch, cap_ch, 0.0, -0.4, 2.7), w=4.0, t=2400, r=10, g=""))
    lampes.append(dict(p=local(ch, cap_ch, 0.0, 2.2, 2.9), w=1.6, t=5200, r=8, g="jour"))
    lampes.append(dict(p=local(ch, cap_ch, 1.15, 3.4, 1.8), w=0.8, t=1900, r=5, g="toujours"))
    # le petit cimetière, à l'ouest de la chapelle, dans sa palissade
    alea_c = np.random.default_rng(12)
    for ligne in range(3):
        for col in range(5):
            if alea_c.random() < 0.2:
                continue
            x, y = tourne(ch[:2], cap_ch, -8.0 - ligne * 2.1 + alea_c.uniform(-0.2, 0.2), -2.6 + col * 1.45 + alea_c.uniform(-0.2, 0.2))
            pose(f"mt_stele_{'abc'[int(alea_c.integers(3))]}", x, y, None, cap_ch + math.pi / 2 + alea_c.uniform(-0.08, 0.08), alea_c.uniform(0.85, 1.15))
    enclos = ((-6.4, -4.2), (-13.6, -4.2), (-13.6, 4.8), (-6.4, 4.8))
    for i, (a_, b_) in enumerate(zip(enclos, enclos[1:] + enclos[:1])):
        n_ = max(1, int(round(math.dist(a_, b_) / 3.0)))
        for k in range(n_):
            if i == 3 and k == 1:          # le portillon
                continue
            (x0, y0), (x1, y1) = [tourne(ch[:2], cap_ch, a_[0] + (b_[0] - a_[0]) * t / n_, a_[1] + (b_[1] - a_[1]) * t / n_) for t in (k, k + 1)]
            pose("mt_palis", (x0 + x1) / 2, (y0 + y1) / 2, min(h(x0, y0), h(x1, y1)), math.atan2(y1 - y0, x1 - x0), 1.0, math.hypot(x1 - x0, y1 - y0) / 3.0)

    # ---------------- ponts, ponton, barque
    for q in ponts:
        x, y, z = q["p"]
        pose("mt_pont", x, y, z, q["cap"], 1.0, max(0.6, (q["long"] + 1.5) / 10.0))
    pt = LIEUX["ponton"]
    pose("mt_ponton", pt[0], pt[1], 0.45, math.radians(62))
    pose("/Game/Bayou/Maillages/SM_barque", *tourne(pt, math.radians(62), 6.5, -2.6), 0.02, math.radians(80))

    # ---------------- belvédère : garde-corps de rondins au bord, bancs
    bx, by = BELVEDERE
    bz = h(bx, by - 8)
    alea = np.random.default_rng(33)
    xs = np.arange(bx - 24, bx + 24.1, 2.4)
    bords = []
    for x in xs:
        ys = np.arange(by + 6, by - 40, -0.5)
        z = pres.lire(np.full_like(ys, x), ys)
        k = np.nonzero(z < z[0] - 2.5)[0]
        bords.append((x, float(ys[k[0]] + 1.6) if len(k) else by - 12))
    for (x0, y0), (x1, y1) in zip(bords, bords[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        a = math.atan2(y1 - y0, x1 - x0)
        xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
        zm = max(h(x0, y0), h(x1, y1))
        pose("mt_garde", xm, ym, zm - 0.08, a, 1.0, L / 2.4)
        boites.append([round(xm, 2), round(ym - 0.1, 2), round(zm + 0.8, 2), L / 2 + 0.2, 0.15, 1.2, round(a, 4)])
        # au-delà des rondins, la lèvre cassée : des blocs de toutes tailles à cheval sur le vide, des bancs de roche juste dessous,
        # des touffes et des buissons accrochés entre eux
        for t in np.arange(0.06, 1.0, 0.16):
            x, y = x0 + (x1 - x0) * t + alea.uniform(-0.3, 0.3), y0 + (y1 - y0) * t - 1.6 + alea.uniform(-0.55, 0.35)
            z = h(x, y + 1.0)
            d = 0.3 + 1.5 * alea.random() ** 2.2
            pose(f"mt_roc_{'abc'[int(alea.integers(3))]}", x, y - d * 0.15, z - d * alea.uniform(0.42, 0.62), alea.uniform(0, 6.28), d)
            if alea.random() < 0.7:
                e = alea.uniform(0.3, 0.8)
                pose("mt_caillou_b", x + alea.uniform(-0.5, 0.5), y + alea.uniform(0.2, 0.9), z - 0.08 * e, alea.uniform(0, 6.28), e)
            for _ in range(int(alea.integers(1, 4))):
                pose(("mt_touffe", "mt_herbe_seche", "mt_touffe", "mt_touffe")[int(alea.integers(4))], x + alea.uniform(-0.6, 0.6), y + alea.uniform(-0.1, 1.0), z - 0.06,
                     alea.uniform(0, 6.28), alea.uniform(0.6, 1.25))
        for t in (0.2, 0.7):
            x, y = x0 + (x1 - x0) * t + alea.uniform(-0.6, 0.6), y0 + (y1 - y0) * t - 2.2 - alea.uniform(0.0, 0.8)
            z = h(x, y + 2.0)
            e = alea.uniform(0.22, 0.42)
            pose(("mt_paroi_a", "mt_paroi_b")[int(alea.integers(2))], x, y + 0.5, z - 7.1 * e - alea.uniform(0.3, 1.4), alea.uniform(-0.35, 0.35), e)
            if alea.random() < 0.8:
                pose(("mt_arbuste_a", "mt_arbuste_b")[int(alea.integers(2))], x + alea.uniform(-0.8, 0.8), y + 0.7, z - 0.5, alea.uniform(0, 6.28), alea.uniform(0.45, 0.9))
    # la terrasse elle-même : terre caillouteuse, touffes au pied du garde-corps et des bancs, feuilles mortes poussées par le vent
    def bord_en(x):
        return float(np.interp(x, [q[0] for q in bords], [q[1] for q in bords]))
    for _ in range(620):
        x = bx + alea.uniform(-20, 20)
        y = bord_en(x) + alea.uniform(-0.3, 10.0) ** 1.0
        u = alea.random()
        z = h(x, y)
        if u < 0.42:
            pose(("mt_caillou_c", "mt_caillou_c", "mt_caillou_a", "mt_galet")[int(alea.integers(4))], x, y, z - 0.015, alea.uniform(0, 6.28), alea.uniform(0.07, 0.3))
        elif u < 0.66:
            pose("mt_feuilles_mortes", x, y, z + 0.012, alea.uniform(0, 6.28), alea.uniform(0.45, 1.0))
        elif y - bord_en(x) < 1.0 or abs(x - bx) > 9:
            pose(("mt_touffe", "mt_herbe_seche")[int(alea.integers(2))], x, y, z - 0.04, alea.uniform(0, 6.28), alea.uniform(0.4, 0.85))
    ym = max(y for x, y in bords if abs(x - bx) < 8)
    for dx, cap in ((-6.0, 0.12), (5.0, -0.1)):
        pose("mt_banc", bx + dx, ym + 3.6, None, cap)
    pose("mt_panneau_guetteur", bx + 9.5, ym + 3.0, None, -0.25)
    vue_bel = (bx - 1.5, ym + 1.35)

    # ---------------- clôtures à lisses autour des prés, meules, feu de camp, panneaux aux carrefours
    def cloture(c, r, a0, a1):
        n = int(abs(a1 - a0) * r / 3.0)
        for k in range(n):
            u, v = a0 + (a1 - a0) * k / n, a0 + (a1 - a0) * (k + 1) / n
            x0, y0, x1, y1 = c[0] + r * math.cos(u), c[1] + r * math.sin(u), c[0] + r * math.cos(v), c[1] + r * math.sin(v)
            d = np.hypot(sent[:, 0] - (x0 + x1) / 2, sent[:, 1] - (y0 + y1) / 2).min()
            if d > 2.6:
                pose("mt_cloture", (x0 + x1) / 2, (y0 + y1) / 2, min(h(x0, y0), h(x1, y1)) - 0.05, math.atan2(y1 - y0, x1 - x0), 1.0, math.hypot(x1 - x0, y1 - y0) / 3.0)

    sent = np.concatenate(list(sentiers.values()))
    cloture(LIEUX["chapelle"], 34, math.radians(-30), math.radians(215))
    cloture((-150, -185), 34, math.radians(140), math.radians(330))
    cloture((-860, -110), 40, math.radians(20), math.radians(170))
    cloture((300, -320), 36, math.radians(-160), math.radians(60))
    for x, y, c in ((-150, -205, 0.3), (-139, -212, 1.9), (282, -302, 0.7), (-878, -140, 2.2)):
        pose("mt_meule", x, y, None, c)
    camp = local(cab, CABANE_CAP, -3.5, -7.0)
    pose("mt_foyer", camp[0], camp[1], None, 0.0)
    lampes.append(dict(p=[camp[0], camp[1], h(camp[0], camp[1]) + 0.5], w=3.2, t=2400, r=10, g=""))
    for nom, p, c in (("mt_panneau_depart", (-915, -103), 0.2), ("mt_panneau_moulin", (-524, -40), 1.2), ("mt_panneau_cascade", (452, 172), 2.7), ("mt_panneau_guetteur", (-420, 40), 0.6)):
        d = np.hypot(sent[:, 0] - p[0], sent[:, 1] - p[1])
        q = sent[int(np.argmin(d))]
        pose(nom, q[0] + 1.9, q[1] + 0.4, None, c)

    # ---------------- la camionnette du départ
    dp = LIEUX["depart"]
    voitures = [dict(mesh="/Game/Ville/Modules/SM_car_pickup", p=[dp[0] - 6, dp[1] + 7, 0.0], cap=0.15, teinte=[0.16, 0.045, 0.03])]
    pose("mt_souche_banc", dp[0] + 3.5, dp[1] + 5.0, None, 0.4)

    # l'aire du départ : herbe rase, cailloux et feuilles, pas un terrain uni
    alea_d = np.random.default_rng(45)
    for _ in range(1500):
        d, a_ = 3.0 + 22.0 * alea_d.random() ** 0.8, alea_d.uniform(0, 6.283)
        x, y = dp[0] + d * math.cos(a_), dp[1] + d * math.sin(a_)
        if math.hypot(x - (dp[0] - 6), y - (dp[1] + 7)) < 4.2 or np.hypot(sent[:, 0] - x, sent[:, 1] - y).min() < 0.9:
            continue
        u = alea_d.random()
        if u < 0.28:
            pose(("mt_caillou_c", "mt_caillou_c", "mt_galet")[int(alea_d.integers(3))], x, y, h(x, y) - 0.02, alea_d.uniform(0, 6.28), alea_d.uniform(0.12, 0.45))
        elif u < 0.52:
            pose("mt_feuilles_mortes", x, y, h(x, y) + 0.01, alea_d.uniform(0, 6.28), alea_d.uniform(0.5, 1.2))
        else:
            pose(("mt_touffe", "mt_touffe", "mt_touffe", "mt_herbe_seche", "mt_herbe_pre")[int(alea_d.integers(5))], x, y, h(x, y) - 0.05, alea_d.uniform(0, 6.28), alea_d.uniform(0.35, 0.9))

    # ---------------- gens : un pêcheur au ponton, deux randonneurs au belvédère, le meunier ; marcheurs sur les sentiers
    def g(perso, sexe, clip, x, y, z, cap, quand="jour"):
        gens.append(dict(perso=perso, sexe=sexe, clip=clip, p=[round(x, 2), round(y, 2), round(z, 2)], cap=round(cap, 3), quand=quand))

    x, y = tourne(pt, math.radians(62), 7.6, 0.4)
    g("Male_Adult_13", "M", "idle_waiting_01", x, y, 0.5, math.radians(62))
    g("Female_Adult_01", "F", "idle_look_around_02", vue_bel[0] + 4.6, vue_bel[1] + 0.2, h(vue_bel[0] + 4.6, vue_bel[1] + 0.2), math.radians(-95))
    g("Male_Adult_05", "M", "idle_neutral_02", vue_bel[0] + 5.8, vue_bel[1] + 0.5, h(vue_bel[0] + 5.8, vue_bel[1] + 0.5), math.radians(-110))
    x, y = tourne(mo[:2], cap_mo, -1.0, -5.0)
    g("Gardener_Male_01", "M", "idle_breathe_01", x, y, h(x, y), cap_mo - math.pi / 2)
    for perso, sexe, nom, v in (("Sports_Male_01", "M", "tour", 1.2), ("Female_Adult_09", "F", "montee", 1.0), ("Male_Adult_19", "M", "lac", 1.1)):
        P = sentiers[nom]
        marcheurs.append(dict(perso=perso, sexe=sexe, v=v, quand="jour", pts=[[round(float(a), 2), round(float(b), 2)] for a, b in P[::4, :2]]))

    # ---------------- bêtes
    r = np.random.default_rng(5)
    for m, c, n, fuit, quand in (("biche", (-150, -200), 3, 18, "crepuscule"), ("biche", (60, -385), 2, 18, ""), ("cerf", (300, -335), 1, 22, "crepuscule"),
                                 ("biche", (-870, -140), 2, 18, "crepuscule"), ("ecureuil", (-330, -90), 3, 6, "jour"), ("ecureuil", (420, -150), 3, 6, "jour"),
                                 ("ecureuil", (-260, 250), 2, 6, "jour")):
        for _ in range(n):
            x, y = c[0] + r.uniform(-14, 14), c[1] + r.uniform(-14, 14)
            betes.append(dict(m=m, p=[round(x, 2), round(y, 2), round(h(x, y), 2)], cap=float(r.uniform(-3, 3)), fuit=fuit, quand=quand))
    for x, y in ((-25, -118), (330, 40), (60, 115)):
        dd = np.arange(0, 60, 0.5)
        a = math.atan2(-20 - y, 170 - x)
        z = pres.lire(x + dd * math.cos(a), y + dd * math.sin(a))
        k = np.nonzero(z < -0.12)[0]
        if len(k):
            d = dd[k[0]]
            betes.append(dict(m="heron_guet", p=[round(x + d * math.cos(a), 2), round(y + d * math.sin(a), 2), -0.12], cap=a, fuit=14, envol=True, quand=""))
    vautours = [dict(c=[-150.0, 430.0, 245.0], n=3, r=60, v=0.11), dict(c=[120.0, -60.0, 150.0], n=2, r=90, v=0.08)]

    # ---------------- sons : la cascade, le torrent, le vent des hauteurs
    lx, ly = CHUTE["pied"]
    sons.append(dict(nom="mt_chute", p=[lx, ly, 17.0], vol=1.0, rayon=8.0, portee=190, quand=""))
    for C, pas, vol in ((torrent, 45.0, 0.75), (ruisseau_bas, 30.0, 0.5)):
        for k in range(0, len(C), int(pas / 2)):
            if -1150 < C[k, 0] < 1100:
                sons.append(dict(nom="mt_torrent", p=[round(float(C[k, 0]), 1), round(float(C[k, 1]), 1), round(float(C[k, 2]) + 0.4, 2)], vol=vol, rayon=5.0, portee=45, quand=""))
    for x, y in (BELVEDERE, (-600, 660), (330, -470)):
        sons.append(dict(nom="mt_vent", p=[x, y, h(x, y) + 6], vol=0.6, rayon=25.0, portee=90, quand=""))

    # ---------------- embruns de la cascade, brumes du matin (lac, torrent, creux)
    cx, cy = CHUTE["levre"]
    embruns = [dict(p=[cx, cy - 12.5, 13.6], r=4.8, n=210, h=5.0), dict(p=[cx, cy - 7.0, 24.8], r=3.2, n=80, h=2.6), dict(p=[cx, cy - 2.2, 36.0], r=2.6, n=60, h=2.2)]
    for k, hm in marches:          # un peu d'écume en l'air aux plus grands ressauts du torrent
        if hm > 0.45 and -1100 < torrent[k, 0] < 0:
            q = torrent[min(k + 1, len(torrent) - 1)]
            embruns.append(dict(p=[round(float(q[0]), 2), round(float(q[1]), 2), round(float(q[2]), 2)], r=1.1, n=6, h=round(min(1.1, 0.3 + hm), 2)))
    brumes = []
    r = np.random.default_rng(9)
    for x, y, z, d, k in ((-300, 0, 2, 100, 0.7), (-620, -40, 8, 120, 0.8), (640, -60, -8, 160, 1.0), (-1050, -20, 14, 150, 0.8), (1000, -130, -16, 220, 1.0)):
        brumes.append([x, y, z, d, k])
    # sur le lac, des écharpes séparées (tailles et densités inégales), avec de l'eau nette entre elles : une seule grande nappe fait une bande blanche
    rb = np.random.default_rng(17)
    for x, y, d in ((60, 40, 34), (105, 70, 22), (150, -30, 46), (225, 30, 30), (275, -75, 38), (330, -30, 24), (190, 105, 26), (30, -55, 28), (355, -105, 20), (120, -95, 18)):
        brumes.append([x + float(rb.uniform(-12, 12)), y + float(rb.uniform(-12, 12)), -1.5, d, round(float(rb.uniform(0.18, 0.42)), 2)])
    # au pied de la chute, l'air chargé d'eau reste à toute heure (6e valeur : brume permanente)
    embruns.append(dict(p=[cx, cy - 15.5, 13.2], r=9.0, n=130, h=2.6))
    brumes += [[cx, cy - 17, 13.5, 17, 0.55, 1], [cx, cy - 8, 24, 11, 0.4, 1]]
    # la fumée des cheminées (la pierre monte à 5,3 m au-dessus du seuil, au pignon gauche)
    fumees = [dict(p=local(cab, CABANE_CAP, -3.3, 0.85, 5.45), n=34)]
    fumees.append(dict(p=local((*LIEUX["cabane2"], zb["cabane2"] + 0.05), math.radians(-35), -3.3, 0.85, 5.45), n=26))
    for x in range(1400, 3200, 420):
        brumes.append([x, -200 + int(r.integers(-150, 150)), -22, 280, 1.0])

    # ---------------- lieux (titres), passage du retour, départ
    for nom, texte, p in (("Le départ des sentiers", "La camionnette attend : tout le reste se fait à pied.", LIEUX["depart"]),
                          ("Le moulin Varenne", "La roue tourne encore, personne ne moud plus.", LIEUX["moulin"]),
                          ("La cabane du trappeur", "La porte n'est jamais fermée à clef.", LIEUX["cabane"]),
                          ("Le lac aux Corbeaux", "Les crêtes s'y regardent.", LIEUX["ponton"]),
                          ("La chapelle des Prés", "Une cloche, six bancs, et le vent.", LIEUX["chapelle"]),
                          ("La chute du Voile", "Trente mètres d'eau sur la roche noire.", (428, 196)),
                          ("Le Rocher du Guetteur", "Cinq crêtes l'une derrière l'autre.", BELVEDERE)):
        lieux.append(dict(nom=nom, texte=texte, p=[float(p[0]), float(p[1]), 0]))
    depart = dict(p=[dp[0] + 1.0, dp[1], round(h(dp[0] + 1.0, dp[1]) + 1.0, 2)], cap=0.0)
    passages = [dict(p=[dp[0] - 6, dp[1] + 7, 0], rayon=5.0, nom="Rentrer au Vieux Carré", carte="/Game/Ville/L_VieuxCarre")]

    # ---------------- limites du domaine : des murs invisibles
    x0, x1, y0, y1 = -1150.0, 1080.0, -620.0, 820.0
    for cx, cy, dx, dy in (((x0 + x1) / 2, y0, (x1 - x0) / 2, 1), ((x0 + x1) / 2, y1, (x1 - x0) / 2, 1), (x0, (y0 + y1) / 2, 1, (y1 - y0) / 2), (x1, (y0 + y1) / 2, 1, (y1 - y0) / 2)):
        boites.append([cx, cy, 150.0, dx, dy, 250.0, 0.0])

    maisons = []
    for o, cap, demi, haut in ((cab, CABANE_CAP, (2.9, 2.3), 2.9), ((ch[0], ch[1], ch[2] + 0.35), cap_ch, (2.8, 4.3), 3.6)):
        maisons.append(dict(c=[o[0], o[1], o[2]], cap=cap, demi=list(demi), haut=haut))

    # ---------------- vues d'essai numérotées (les mêmes à chaque itération)
    vues = []

    def vue(nom, x, y, z, vers, tangage, heure, champ=75, duree=5, pluie=-1, dz=None):
        z = h(x, y) + 1.7 if z is None else z
        if dz is not None:          # on vise le point à cette altitude
            tangage = round(math.degrees(math.atan2(dz - z, math.hypot(vers[0] - x, vers[1] - y))), 1)
        cap = math.degrees(math.atan2(vers[1] - y, vers[0] - x))
        vues.append(dict(nom=nom, p=[round(float(x), 2), round(float(y), 2), round(float(z), 2)], cap=round(cap, 1), tangage=tangage, heure=heure, champ=champ, duree=duree, pluie=pluie))

    vue("01_belvedere_matin", vue_bel[0], vue_bel[1] + 0.5, None, (120, -300), -7, 9.3, 80)
    vue("02_belvedere_aube", vue_bel[0], vue_bel[1] + 0.5, None, (420, -200), -6, 6.6, 80)
    vue("03_belvedere_couchant", vue_bel[0] - 3, vue_bel[1] + 0.5, None, (-900, 130), -4, 18.2, 80)
    s = tourne(pt, math.radians(62), 7.5, -0.6)
    vue("04_lac_reflet", s[0], s[1], 2.1, (150, 260), 1, 9.0, 82)
    vue("05_lac_couchant", 246, -154, None, (-200, 90), 1, 18.25, 80)
    vue("06_lac_est", 404, -62, None, (-120, 30), -1, 16.6, 75)
    vue("07_cascade", 423, 193, None, (429, 252), 13, 10.5, 76)
    k = int(np.argmin(np.abs(torrent[:, 0] + 455)))
    vue("08_torrent", torrent[k, 0], torrent[k, 1], torrent[k, 2] + 1.5, (torrent[k - 12, 0], torrent[k - 12, 1]), -6, 11.0, 72)
    x, y = tourne(mo[:2], cap_mo, 16.0, -13.0)          # depuis l'autre berge, en aval : la façade, la roue, la rivière et le seuil
    vue("09_moulin", x, y, max(h(x, y), 0) + 1.9, local(mo, cap_mo, 4.0, 2.0)[:2], 0, 11.0, 72)
    P = sentiers["montee"]
    k = int(len(P) * 0.22)
    vue("10_sentier_foret", P[k, 0], P[k, 1], None, (P[k + 9, 0], P[k + 9, 1]), 1, 10.0, 75)
    P = sentiers["lac"]
    k = int(len(P) * 0.35)
    vue("11_sous_bois", P[k, 0], P[k, 1], h(P[k, 0], P[k, 1]) + 1.0, (P[k + 6, 0] + 3, P[k + 6, 1] - 3), -13, 11.5, 65)
    vue("12_pre_chapelle", ch[0] + 26, ch[1] - 34, None, (ch[0] - 14, ch[1] + 30), 4, 17.0, 75)
    x, y = tourne(cab[:2], CABANE_CAP, 9.0, -8.0)
    vue("13_cabane", x, y, None, (cab[0], cab[1]), 2, 16.0, 72, dz=cab[2] + 2.0)
    x, y = tourne(cab[:2], CABANE_CAP, 2.0, -1.55)
    a = local(cab, CABANE_CAP, -2.0, 1.0)
    vue("14_cabane_dedans", x, y, cab[2] + 0.32 + 1.55, (a[0], a[1]), -9, 14.0, 85, 6)
    vue("15_cabane_feu", x, y, cab[2] + 0.32 + 1.55, (a[0], a[1]), -9, 21.0, 85, 6)
    s = tourne(pt, math.radians(62), 7.5, -0.6)
    vue("16_nuit_etoiles", s[0], s[1], 2.1, (150, 260), 14, 22.0, 85)
    vue("17_pluie_lac", 246, -154, None, (60, 80), 1, 14.0, 80, 9, 2)
    vue("18_crete", -600, 660, h(-600, 660) + 12, (-200, -1200), -5, 9.8, 78)
    vue("19_depart", dp[0] + 7, dp[1] - 3, None, (dp[0] - 30, dp[1] + 12), 0, 10.0, 72)
    vue("20_aerienne", -640, -560, 330.0, (240, 160), -17, 10.0, 75)
    vue("21_crepuscule_cabane", *tourne(cab[:2], CABANE_CAP, -10.0, -7.5), None, (cab[0], cab[1]), 3, 18.7, 70)
    x, y = tourne(ch[:2], cap_ch, 0.35, -3.9)
    a = local(ch, cap_ch, -0.2, 3.0)
    vue("22_chapelle_dedans", x, y, ch[2] + 0.4 + 1.6, (a[0], a[1]), -5, 14.0, 82, 6)
    k = int(np.argmin(np.abs(torrent[:, 0] + 640)))
    q, q2 = torrent[k], torrent[max(k - 14, 0)]
    vue("23_torrent_ressauts", q[0], q[1], float(q[2]) + 2.6, (q2[0], q2[1]), -13, 15.0, 66)
    x, y = tourne(mo[:2], cap_mo, 16.0, 13.0)          # depuis le bord de la retenue : la prise d'eau, le bief, le seuil
    a = local(mo, cap_mo, 4.0, 5.0)
    vue("24_moulin_bief", x, y, 57.0, (a[0], a[1]), -13, 9.8, 74)
    x, y = tourne(mo[:2], cap_mo, 9.0, -19.0)          # au ras de l'eau, depuis l'aval
    a = local(mo, cap_mo, 7.0, 4.0)
    vue("25_moulin_riviere", x, y, 51.5 + 1.5, (a[0], a[1]), 3, 9.3, 70)
    (DATA / "vues.json").write_text(json.dumps(dict(vues=vues), ensure_ascii=False, indent=1), encoding="utf-8")

    return dict(copies=copies, boites=boites, lampes=lampes, sons=sons, gens=gens, marcheurs=marcheurs, betes=betes, vautours=vautours, lieux=lieux, depart=depart,
                passages=passages, voitures=voitures, embruns=embruns, brumes=brumes, fumees=fumees, roue=dict(p=roue, cap=cap_mo), feu=feu, camp=[camp[0], camp[1], h(camp[0], camp[1]) + 0.12],
                maisons=maisons, cabane=dict(p=list(cab), cap=CABANE_CAP))
