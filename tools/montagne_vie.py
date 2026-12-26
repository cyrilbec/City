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


def decor(pres, zb, sentiers, ponts, torrent, ruisseau_bas, LIEUX, CHUTE, BELVEDERE):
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
    for dx, dy, z, w, t, r, g in ((-1.95, 0.9, 1.0, 9.0, 1800, 9, "toujours"), (0.9, -0.55, 1.5, 3.0, 2200, 7, "toujours"), (1.6, 1.5, 2.1, 1.5, 2400, 6, ""),
                                  (0.0, 0.0, 2.2, 1.4, 6500, 7, "jour"), (-0.9, -3.4, 2.1, 2.5, 2100, 8, "")):
        lampes.append(dict(p=local(cab, CABANE_CAP, dx, dy, z), w=w, t=t, r=r, g=g))
    feu = local(cab, CABANE_CAP, -2.25, 0.85, 0.35)
    sons.append(dict(nom="mt_feu", p=feu, vol=0.8, rayon=1.0, portee=9, quand=""))
    for nom, cap, nm in (("cabane2", math.radians(-35), "mt_cabane_b"), ("cabane3", math.radians(160), "mt_cabane_c")):
        o = (*LIEUX[nom], zb[nom] + 0.05)
        pose(nm, o[0], o[1], o[2], cap)
        lampes.append(dict(p=local(o, cap, 0.0, -2.9, 2.1), w=2.5, t=2100, r=8, g=""))
    mo = (*LIEUX["moulin"], zb["moulin"] + 0.05)
    # la roue trempe dans le torrent : le moulin lui présente son pignon droit
    i = int(np.argmin(np.hypot(torrent[:, 0] - mo[0], torrent[:, 1] - mo[1])))
    cap_mo = math.atan2(torrent[i, 1] - mo[1], torrent[i, 0] - mo[0])          # +x local vers l'eau
    pose("mt_moulin", mo[0], mo[1], mo[2], cap_mo)
    roue = local(mo, cap_mo, 4.9, 0.0, 1.55)
    lampes.append(dict(p=local(mo, cap_mo, 0.0, -3.6, 2.4), w=3.0, t=2200, r=10, g=""))
    sons.append(dict(nom="mt_roue", p=roue, vol=0.7, rayon=2.0, portee=30, quand=""))
    ch = (*LIEUX["chapelle"], zb["chapelle"] + 0.05)
    cap_ch = math.radians(12)
    pose("mt_chapelle", ch[0], ch[1], ch[2], cap_ch)
    lampes.append(dict(p=local(ch, cap_ch, 0.0, -5.6, 2.6), w=3.0, t=2200, r=10, g=""))
    lampes.append(dict(p=local(ch, cap_ch, 0.0, 0.0, 2.6), w=5.0, t=2400, r=10, g=""))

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
        # au-delà des rondins, des blocs et des buissons accrochés à la lèvre : la paroi ne commence pas au cordeau
        for t in (0.15, 0.5, 0.85):
            x, y = x0 + (x1 - x0) * t + alea.uniform(-0.6, 0.6), y0 + (y1 - y0) * t - alea.uniform(0.7, 1.5)
            z = max(h(x, y), min(h(x0, y0), h(x1, y1)) - 1.3)
            pose("mt_bloc", x, y, z - 0.45, alea.uniform(0, 6.28), alea.uniform(0.28, 0.65))
            pose(("mt_arbuste_a", "mt_arbuste_b")[int(alea.integers(2))], x + alea.uniform(-0.8, 0.8), y + 0.1, z - 0.1, alea.uniform(0, 6.28), alea.uniform(0.55, 0.9))
            pose("mt_touffe", x + alea.uniform(-0.9, 0.9), y + 0.6, z - 0.05, alea.uniform(0, 6.28), alea.uniform(0.8, 1.3))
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
    lampes.append(dict(p=[camp[0], camp[1], h(camp[0], camp[1]) + 0.5], w=4.0, t=1800, r=10, g=""))
    for nom, p, c in (("mt_panneau_depart", (-915, -103), 0.2), ("mt_panneau_moulin", (-488, -74), 1.2), ("mt_panneau_cascade", (452, 172), 2.7), ("mt_panneau_guetteur", (-420, 40), 0.6)):
        d = np.hypot(sent[:, 0] - p[0], sent[:, 1] - p[1])
        q = sent[int(np.argmin(d))]
        pose(nom, q[0] + 1.9, q[1] + 0.4, None, c)

    # ---------------- la camionnette du départ
    dp = LIEUX["depart"]
    voitures = [dict(mesh="/Game/Ville/Modules/SM_car_pickup", p=[dp[0] - 6, dp[1] + 7, 0.0], cap=0.15, teinte=[0.16, 0.045, 0.03])]
    pose("mt_souche_banc", dp[0] + 3.5, dp[1] + 5.0, None, 0.4)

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
    embruns = [dict(p=[lx, ly - 4.0, 13.6], r=5.5, n=240, h=5.5)]
    brumes = []
    r = np.random.default_rng(9)
    for x, y, z, d, k in ((170, -20, -3, 170, 1.0), (40, 20, -2, 90, 0.8), (320, -60, -2, 110, 0.9), (-300, 0, 2, 100, 0.7), (-620, -40, 8, 120, 0.8), (640, -60, -8, 160, 1.0),
                          (-1050, -20, 14, 150, 0.8), (1000, -130, -16, 220, 1.0), (428, 215, 14, 35, 0.6)):
        brumes.append([x, y, z, d, k])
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
    for o, cap, demi, haut in ((cab, CABANE_CAP, (2.9, 2.3), 2.9),):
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
    x, y = tourne(mo[:2], cap_mo, 6.0, -13.0)
    vue("09_moulin", x, y, max(h(x, y), 0) + 2.2, (mo[0], mo[1]), 2, 16.2, 70)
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
    (DATA / "vues.json").write_text(json.dumps(dict(vues=vues), ensure_ascii=False, indent=1), encoding="utf-8")

    return dict(copies=copies, boites=boites, lampes=lampes, sons=sons, gens=gens, marcheurs=marcheurs, betes=betes, vautours=vautours, lieux=lieux, depart=depart,
                passages=passages, voitures=voitures, embruns=embruns, brumes=brumes, roue=dict(p=roue, cap=cap_mo), feu=feu, camp=[camp[0], camp[1], h(camp[0], camp[1]) + 0.12],
                maisons=maisons, cabane=dict(p=list(cab), cap=CABANE_CAP))
