"""Animations des oiseaux percheurs : une pose se décrit par quelques réglages (corps, tête, ailes, queue, pattes), la cinématique fait le reste.

Longueurs en fraction de L, angles en degrés, temps t de 0 à 1.
"""
import math

import numpy as np

import commun as C
from oiseau import axe_angle

A_ = C.Animation
clef, pics, lisse, saccade = C.clef, C.pics, C.lisse, C.saccade
S = math.sin
TAU = 2 * math.pi

DEFAUT = dict(dx=0., dz=0., tangage=0., roulis=0., lacet=0., dos=0.,
              tx=0., ty=0., tz=0., t_tangage=0., t_lacet=0., t_roulis=0.,
              bec=0., paup=0., huppe=0.,
              q=0., q_lacet=0., q_eventail=0.,
              pli=1., batt=0., balai=0., tors=0., coude=0., poignet=0., etale=1.,
              rentre=0., pied_dx=0., pied_dz=0., pied_t=0., serre=0., patte_beta=0., patte_tend=0.)


def chaine_du_cou(oi, p, e):
    """Cou à plusieurs vertèbres : la forme est un mélange de silhouettes (fiche, "cou_formes"), puis on rend à chaque os sa longueur."""
    sq, L = oi.sq, oi.L
    noms = oi.cou + ["tete"]
    repos = np.array([sq.tete[sq.i[n]] for n in noms])
    forme = repos.copy()
    for nom, w in (e.get("formes") or {}).items():
        if w:
            pts = oi.f["cou_formes"][nom]
            cible = np.array([[oi.Ctr[0] + x * L, 0, oi.Ctr[2] + z * L] for x, z in pts])
            forme[1:] += (cible - repos)[1:] * float(w)
    Q_ = np.array([p.point("poitrine", q) for q in forme])
    base = p.monde(oi.cou[0])[1]
    Q_ += base - Q_[0]
    n = len(noms) - 1
    Rc = p.monde("poitrine")[0]
    ecart = Rc @ np.array([e["tx"], e["ty"], e["tz"]]) * L
    fr = np.linspace(0, 1, n + 1)[:, None]
    P = Q_ + ecart * fr ** 1.5 + np.array([0, 1., 0]) * (e.get("cou_lat", 0.) * L * np.sin(math.pi * fr))
    cible = P[-1].copy()
    long_ = np.linalg.norm(np.diff(repos, axis=0), axis=1)
    cible_d = cible - base
    d = np.linalg.norm(cible_d)
    if d > long_.sum() * .999:
        cible = base + cible_d / d * long_.sum() * .999
    for _ in range(6):
        P[-1] = cible
        for j in range(n - 1, -1, -1):
            P[j] = P[j + 1] + C.unite(P[j] - P[j + 1]) * long_[j]
        P[0] = base
        for j in range(n):
            P[j + 1] = P[j] + C.unite(P[j + 1] - P[j]) * long_[j]
    cote = Rc @ np.array([0, 1., 0])
    for j in range(n):
        p.oriente(noms[j], C.aligne(C.unite(repos[j + 1] - repos[j]), (0, 1, 0), C.unite(P[j + 1] - P[j]), cote))


def pose(oi, **k):
    """Les clés suffixées _L ou _R ne valent que pour un côté."""
    e = dict(DEFAUT)
    e.update(k)
    L, sq = oi.L, oi.sq
    p = C.Pose(sq)
    d, u = oi.d, oi.u
    ib = sq.i["bassin"]
    p.t[ib] = np.array([e["dx"], 0, e["dz"]]) * L
    p.L[ib] = C.rot(e["lacet"], e["tangage"], e["roulis"])
    p.tourne("poitrine", C.ry(e["dos"]))
    # ---- cou et tête : la tête reste d'aplomb dans le monde, le cou la suit
    if len(oi.cou) == 1:
        repos_t = sq.tete[sq.i["tete"]]
        base = p.point("poitrine", repos_t)
        cible = base + np.array([e["tx"], e["ty"], e["tz"]]) * L
        cou = p.monde("cou")[1]
        R0, _ = p.monde("poitrine")
        v0 = R0 @ (repos_t - sq.tete[sq.i["cou"]])
        v1 = cible - cou
        axe = np.cross(v0, v1)
        if np.linalg.norm(axe) > 1e-9:
            ang = math.degrees(math.acos(float(np.clip(C.unite(v0) @ C.unite(v1), -1, 1))))
            p.oriente("cou", axe_angle(axe, ang * .9) @ R0)
        p.place("tete", cible)
    else:
        chaine_du_cou(oi, p, e)
    p.oriente("tete", C.rot(e["t_lacet"], e["t_tangage"], e["t_roulis"]))
    p.tourne("bec_bas", C.ry(e["bec"]))
    p.tourne("huppe", C.ry(e["huppe"]))
    for c, s in (("L", 1), ("R", -1)):
        if e["paup"] > .5:
            p.tourne(f"oeil_{c}", axe_angle((.30, s * 1., .06), 0) @ axe_angle(C.unite(np.cross(C.unite((.30, s * 1., .06)), (0, 0, 1))), 180))
    p.tourne("queue", C.rot(e["q_lacet"], e["q"], 0))
    p.tourne("queue_L", C.rz(-e["q_eventail"]))
    p.tourne("queue_R", C.rz(e["q_eventail"]))
    # ---- ailes
    for c, s in (("L", 1), ("R", -1)):
        g = lambda n: e.get(f"{n}_{c}", e[n])
        w = float(np.clip(g("pli"), 0, 1))
        dehors = np.array([0, s, 0.])
        epaule = axe_angle(u, s * g("balai")) @ axe_angle(d, s * g("batt")) @ axe_angle((0, 1, 0), g("tors"))
        bras = dict(aile_bras=epaule, aile_avant=axe_angle(u, -s * g("coude")), aile_main=axe_angle(u, s * g("poignet")) @ axe_angle(d, s * g("batt") * .25))
        for n, R in bras.items():
            p.L[sq.i[f"{n}_{c}"]] = R
        for pl in oi.plumes:
            if pl["cote"] == s and pl["os"][0] == "p":
                p.L[sq.i[pl["os"]]] = axe_angle(u, s * (g("etale") - 1) * pl["phi"] * .45)
        if w <= 0:
            continue
        noms = [f"cb_{c}", f"ca_{c}", f"cm_{c}"] + sorted({pl["os"] for pl in oi.plumes if pl["cote"] == s and pl["os"][0] in "pst"})
        deploye = {n: p.monde(n) for n in noms}
        for n in ("aile_bras", "aile_avant", "aile_main"):
            nom = f"{n}_{c}"
            R_pli = oi.pli[nom]
            par = sq.noms[sq.parent[sq.i[nom]]]
            # le repli est donné dans le repère du corps : on le ramène au parent
            Rc = p.monde("poitrine")[0]
            R_monde = Rc @ R_pli
            Rp = p.monde(par)[0]
            p.L[sq.i[nom]] = C.slerp(p.L[sq.i[nom]], Rp.T @ R_monde, w)
        Rb, Pb = p.monde("bassin")
        for n in noms:
            R_sp, P_sp = deploye[n]
            repli = oi.pli[n]
            r0, a, nrm = repli[:3]
            if n[0] == "c":
                R_rep = repli[3]
                P_rep = r0 + R_rep @ np.zeros(3)
                P_rep = r0
            else:
                pl = next(q for q in oi.plumes if q["os"] == n)
                R_rep = C.aligne(pl["axe"], pl["normale"], a, nrm)
                P_rep = r0
            P_f = Pb + Rb @ (P_rep - sq.tete[sq.i["bassin"]])
            R_f = Rb @ R_rep
            p.oriente(n, C.slerp(R_sp, R_f, w))
            p.place(n, P_sp * (1 - w) + P_f * w)
    # ---- pattes
    Rb, Pb = p.monde("bassin")
    for c, s in (("L", 1), ("R", -1)):
        g = lambda n: e.get(f"{n}_{c}", e[n])
        h, ge, ch, pi = oi.patte_art[c]
        sol = pi + np.array([g("pied_dx"), 0, g("pied_dz")]) * L
        rentre = float(np.clip(g("rentre"), 0, 1))
        rx_, ry_, rz_ = oi.f.get("replie", (-.135, .055, -.095))
        replie = Pb + Rb @ (np.array([oi.Ctr[0] + rx_ * L, s * ry_ * L, oi.Ctr[2] + rz_ * L]) - sq.tete[sq.i["bassin"]])
        F = sol * (1 - rentre) + replie * rentre
        v_t = ch - pi
        v_sol = C.rz(e["lacet"] * .0) @ C.ry(g("patte_beta")) @ v_t
        v_vol = Rb @ C.ry(92) @ v_t
        v = C.unite(v_sol * (1 - rentre) + v_vol * rentre) * np.linalg.norm(v_t)
        atteinte = C.deux_os(p, f"cuisse_{c}", f"jambe_{c}", ch, F + v, Rb @ np.array([1., 0, .1]))
        # tarse : de la cheville vers le pied
        v0, v1 = pi - ch, F - atteinte
        n0 = np.array([0, 1., 0])
        n1 = Rb @ n0
        p.oriente(f"tarse_{c}", C.aligne(C.unite(v0), np.cross(C.unite(v0), n0), C.unite(v1), np.cross(C.unite(v1), n1)))
        Rt = p.monde(f"tarse_{c}")[0]
        R_pied = C.slerp(C.rot(e["lacet"], g("pied_t"), 0), Rt, rentre)
        p.oriente(f"pied_{c}", R_pied)
        serre = g("serre") + 35 * rentre
        p.tourne(f"doigts_{c}", C.ry(serre))
        p.tourne(f"pouce_{c}", C.ry(-serre * .8))
    return p


def battement(t, amp=1., ang0=4.):
    """Un battement : t 0 = aile haute ; .0-.55 abaissée (étendue), .55-1 relevée (repliée)."""
    u = t % 1.
    if u < .55:
        v = u / .55
        b = ang0 + amp * (62 * math.cos(math.pi * v))
        return dict(batt=b, balai=-16 * S(math.pi * v), tors=12 * S(math.pi * v), coude=4, poignet=4, etale=1.0)
    v = (u - .55) / .45
    b = ang0 - amp * (62 * math.cos(math.pi * v))
    r_ = S(math.pi * v)
    return dict(batt=b, balai=10 * r_, tors=-14 * r_, coude=4 + 34 * r_, poignet=4 + 58 * r_, etale=1 - .45 * r_)


def animations(oi, fiche):
    L = oi.L
    hz = fiche.battement_hz
    inc = oi.inc
    g = oi.gros
    res = []
    r = C.rng("anim", fiche.id)

    def anim(nom, duree, f, **k):
        res.append(A_(nom, duree, f, **k))

    souffle = lambda t, n=4: S(TAU * t * n)
    base = lambda t, n: dict(dz=.0035 * souffle(t, n))

    # ---------------- au repos : la tête saute d'un point à l'autre, la queue donne des coups secs
    tete1 = [(0, (0, 0, 0, 0)), (.14, (48, -4, 6, 0)), (.33, (52, 10, -18, .004)), (.55, (-42, -2, 4, 0)), (.71, (-58, 14, 22, .006)), (.88, (-8, 4, -4, 0))]

    def f_repos(t):
        v = saccade(t, tete1, .035)
        return pose(oi, t_lacet=v[0], t_tangage=v[1], t_roulis=v[2], tz=v[3], paup=1 if .455 < t < .49 else 0,
                    q=7 * pics(t, [.22, .26, .78], .03), huppe=-6 * pics(t, [.6], .12), **base(t, 6))
    anim("repos", 3.6, f_repos)

    def f_repos2(t):
        gonfle = pics(t, [.45], .16)
        ebroue = pics(t, [.45], .12) * S(TAU * t * 26)
        v = saccade(t, [(0, (0, 0)), (.2, (-30, 8)), (.62, (24, -6)), (.86, (0, 0))], .04)
        return pose(oi, t_lacet=v[0] + 14 * ebroue, t_tangage=v[1], roulis=7 * ebroue, pli=1 - .22 * gonfle, batt=14 * ebroue, coude=24, poignet=50,
                    q=10 * ebroue + 6 * gonfle, q_eventail=10 * gonfle, q_lacet=12 * pics(t, [.7, .76], .025), dz=-.018 * gonfle)
    anim("repos_ebroue", 2.4, f_repos2)

    # ---------------- saut à pieds joints et marche
    pas_saut = .42 if fiche.saute else .30

    def f_saut(t):
        # 0-.3 ramassé, .3-.75 en l'air, .75-1 reçu ; sur place (le jeu avance la bête à la vitesse donnée)
        h = clef(t, [(0, 0), (.18, 0), (.32, .02), (.52, .15), (.72, .03), (.8, 0), (1, 0)])
        flex = clef(t, [(0, -.02), (.2, -.05), (.34, .012), (.6, .005), (.82, -.045), (1, -.02)])
        px = clef(t, [(0, 0), (.3, -.05), (.55, .02), (.75, .06), (.8, .055), (1, 0)])
        air = clef(t, [(0, 0), (.3, 0), (.42, 1), (.68, 1), (.78, 0), (1, 0)])
        return pose(oi, dz=h + flex, tangage=clef(t, [(0, 4), (.25, 9), (.45, -6), (.75, 2), (1, 4)]), pied_dz=h * .9 + .03 * air, pied_dx=px, pied_t=18 * air,
                    serre=28 * air, t_tangage=clef(t, [(0, 0), (.25, 6), (.5, -4), (1, 0)]), q=clef(t, [(0, 0), (.2, -5), (.4, 10), (.8, -12), (1, 0)]),
                    tx=-px * .35, tz=-h * .25)
    anim("saut", .40, f_saut, vitesse=pas_saut * L / .40, evenements=[(.8, "pas")])

    lp, T_m = .22, .53

    def pied_marche(t, dec):
        u = (t + dec) % 1.
        if u < .6:                                   # appui : le pied recule à la vitesse du corps
            return lp * (.3 - u), 0., 0.
        v = (u - .6) / .4
        return lp * (-.3 + .6 * lisse(0, 1, v)), .075 * S(math.pi * v), 40 * S(math.pi * v)

    def f_marche(t):
        a, b = pied_marche(t, 0), pied_marche(t, .5)
        tete_x = .045 * (lisse(0, 1, min(1, ((t * 2) % 1) * 2.2)) - .5) - .045 * (((t * 2) % 1) - .5)      # la tête se fixe puis bondit
        return pose(oi, pied_dx_L=a[0], pied_dz_L=a[1], pied_t_L=a[2], pied_dx_R=b[0], pied_dz_R=b[1], pied_t_R=b[2], serre_L=a[2] * .7, serre_R=b[2] * .7,
                    dz=-.012 + .010 * S(TAU * t * 2), roulis=4.5 * S(TAU * t), lacet=3 * S(TAU * t), tx=tete_x, q_lacet=-6 * S(TAU * t), tangage=8, t_tangage=-4)
    anim("marche", T_m, f_marche, vitesse=lp / .6 * L / T_m, evenements=[(0., "pas"), (.5, "pas")])

    # ---------------- vol
    def en_vol(t, **k):
        d = dict(pli=0., rentre=1., tangage=inc - 6, t_tangage=4, q=-8, tz=-.012, tx=.035)
        d.update(k)
        return d

    n_batt = 5
    duree_bond = (n_batt / hz) / .72
    bonds = fiche.L < .26

    def f_vol(t):
        if not bonds:
            u = (t * n_batt) % 1.
            b = battement(u)
            return pose(oi, **en_vol(t, dz=.025 * S(TAU * u + 1.2), q=-8 + 6 * S(TAU * u), q_eventail=6, **b))
        if t < .72:                                   # rafale de battements
            u = (t / .72 * n_batt) % 1.
            b = battement(u)
            monte = clef(t, [(0, -.10), (.72, .14)])
            return pose(oi, **en_vol(t, dz=monte + .025 * S(TAU * u + 1.2), tangage=inc - 6 - 12 * S(math.pi * t / .72), q=-8 + 6 * S(TAU * u), q_eventail=6, **b))
        v = (t - .72) / .28                           # ailes serrées : le corps file puis retombe
        w = clef(v, [(0, 0), (.25, .97), (.75, .97), (1, 0)])
        b = battement(0., .7)
        return pose(oi, **{**en_vol(t, dz=.14 - .24 * v + .09 * S(math.pi * v), tangage=inc - 14 + 22 * v, q=-5), **b, "pli": w})
    anim("vol_battu", duree_bond if bonds else n_batt / hz, f_vol, vitesse=(8.5 if fiche.L < .2 else 9.5),
         evenements=[((i / n_batt) * (.72 if bonds else 1.), "battement") for i in range(n_batt)])

    def f_plane(t):
        return pose(oi, **en_vol(t, batt=9 + 3 * S(TAU * t), balai=8, coude=8, poignet=14, etale=1.0, tors=2 * S(TAU * t * 2), roulis=7 * S(TAU * t), q_eventail=14,
                                 q=-4 + 3 * S(TAU * t * 2), dz=.01 * S(TAU * t), t_lacet=10 * S(TAU * t)))
    anim("vol_plane", 2.0, f_plane, vitesse=7.0)

    def f_envol(t):
        ouvre = clef(t, [(0, 1), (.16, 1), (.27, 0), (1, 0)])
        u = max(0., (t - .24) / .30)
        b = battement(u, 1.15, 10) if t > .24 else dict(batt=30, balai=0, tors=0, coude=10, poignet=10, etale=1)
        monte = clef(t, [(0, 0), (.14, -.075), (.28, .10), (.55, .42), (1, 1.05)])
        saute_ = clef(t, [(0, 0), (.2, 0), (.34, 1), (1, 1)])
        return pose(oi, dz=monte, dx=clef(t, [(0, 0), (.14, -.02), (.4, .22), (1, .85)]), tangage=clef(t, [(0, 0), (.14, 22), (.3, -4), (.55, 6), (1, inc - 14)]),
                    pli=ouvre, rentre=saute_, pied_dz=clef(t, [(0, 0), (.2, 0), (.3, .08), (1, .3)]), pied_dx=clef(t, [(0, 0), (.2, 0), (1, .3)]),
                    q=clef(t, [(0, 0), (.14, -14), (.35, 12), (1, -8)]), q_eventail=clef(t, [(0, 0), (.25, 24), (1, 8)]),
                    huppe=clef(t, [(0, 0), (.1, 8), (1, 20)]), t_tangage=clef(t, [(0, 0), (.14, 10), (.4, -8), (1, 4)]), **b)
    anim("envol", .80, f_envol, boucle=False, evenements=[(.14, "envol"), (.24, "battement"), (.54, "battement"), (.84, "battement")], transitions=dict(de="repos", vers="vol_battu"))

    def f_atterrit(t):
        freine = clef(t, [(0, 0), (.3, 1), (.72, 1), (.86, 0), (1, 0)])
        u = t * .9 * hz * .9
        b = battement(u, clef(t, [(0, .7), (.3, 1.05), (.75, .9), (1, .3)]), clef(t, [(0, 8), (.5, 26), (.8, 30), (1, 6)]))
        b["balai"] += -26 * freine
        b["tors"] += -20 * freine
        return pose(oi, dz=clef(t, [(0, .95), (.35, .45), (.72, .05), (.82, -.07), (1, 0)]), dx=clef(t, [(0, -.85), (.35, -.35), (.72, -.02), (1, 0)]),
                    tangage=clef(t, [(0, inc - 10), (.35, -18), (.68, -22), (.82, 12), (1, 0)]), pli=clef(t, [(0, 0), (.78, 0), (.96, 1), (1, 1)]),
                    rentre=clef(t, [(0, 1), (.3, .65), (.66, 0), (1, 0)]), pied_dz=clef(t, [(0, .5), (.3, .3), (.72, 0), (1, 0)]),
                    pied_dx=clef(t, [(0, -.2), (.4, .12), (.72, 0), (1, 0)]), pied_t=clef(t, [(0, 0), (.4, -30), (.72, 0), (1, 0)]),
                    q=clef(t, [(0, -8), (.35, -26), (.75, -30), (.85, 14), (1, 0)]), q_eventail=clef(t, [(0, 8), (.35, 34), (.75, 34), (1, 0)]),
                    huppe=clef(t, [(0, 20), (.8, 12), (.9, -10), (1, 0)]), t_tangage=clef(t, [(0, 4), (.5, -6), (1, 0)]), **b)
    anim("atterrissage", .95, f_atterrit, boucle=False, evenements=[(.2, "battement"), (.52, "battement"), (.76, "pas")], transitions=dict(de="vol_battu", vers="repos"))

    # ---------------- manger, boire
    def picore(t, coups):
        return pics(t, coups, .045)

    def baisse(k):
        """0 : debout ; 1 : bec au sol."""
        zb = oi.bec_base[2] / L
        chute = max(0., zb - .03)
        return dict(tangage=46 * k, dz=-.075 * k * g, tz=-max(0., chute - .26) * k, tx=.06 * k, t_tangage=48 * k, q=16 * k, pied_t=0)

    def f_manger(t):
        k = clef(t, [(0, 0), (.08, .72), (.62, .72), (.72, 0), (1, 0)])
        c = picore(t, [.16, .24, .40, .54])
        d = baisse(k + .28 * c)
        d["bec"] = 16 * max(pics(t, [.13, .21, .37, .51], .03), .5 * pics(t, [.8, .84, .88], .02))
        v = saccade(t, [(0, 0), (.3, 16), (.46, -12), (.6, 0), (.74, -44), (.9, 6)], .035)
        d["t_lacet"] = v
        return pose(oi, **d)
    anim("manger", 2.6, f_manger, evenements=[(.16, "picore"), (.24, "picore"), (.40, "picore"), (.54, "picore")])

    def f_boire(t):
        k = clef(t, [(0, 0), (.16, 1.0), (.34, 1.0), (.52, -.22), (.74, -.22), (.90, 0), (1, 0)])
        d = baisse(max(k, 0))
        if k < 0:
            d = dict(t_tangage=150 * k, tz=-.10 * k, tangage=20 * k)
        d["bec"] = 8 * pics(t, [.25, .30, .60, .66], .02)
        return pose(oi, **d)
    anim("boire", 2.0, f_boire, evenements=[(.24, "gorgee"), (.60, "deglutit")])

    # ---------------- toilette : lisser le poitrail, puis le dos et l'aile, se gratter la tête
    def f_toilette(t):
        a = clef(t, [(0, 0), (.08, 1), (.30, 1), (.38, 0), (1, 0)])                    # poitrail
        b = clef(t, [(0, 0), (.34, 0), (.44, 1), (.70, 1), (.78, 0), (1, 0)])          # aile gauche
        c = clef(t, [(0, 0), (.74, 0), (.82, 1), (.92, 1), (1, 0)])                    # grattage
        fr = S(TAU * t * 22)
        aile = dict(pli_L=1 - .35 * b, batt_L=30 * b, coude_L=20 * b, poignet_L=44 * b)
        grat = dict(rentre_R=0., pied_dz_R=(.26 + .03 * S(TAU * t * 30)) * c * (oi.Ctr[2] / L / .27), pied_dx_R=.14 * c, pied_t_R=-45 * c, serre_R=20 * c)
        return pose(oi, tz=-.13 * a - .02 * b, tx=-.045 * a - .16 * b + .02 * c, ty=.10 * b - .04 * c, t_tangage=82 * a + 30 * b + 12 * c + 6 * fr * (a + b),
                    t_lacet=132 * b + 6 * fr * b, t_roulis=-38 * c + 7 * S(TAU * t * 30) * c, roulis=-8 * c, dz=-.02 * (a + c), bec=10 * (a + b) * max(0, fr),
                    q=4 * fr * b, huppe=-8 * a, paup=1 if c > .9 else 0, **aile, **grat)
    anim("toilette", 4.2, f_toilette)

    # ---------------- dormir : boule, tête enfouie dans le dos, un oeil clos
    def f_dormir(t):
        v = .006 * S(TAU * t * 2)
        cib = oi.p(.075, .115 + .03 * (g - 1)) + np.array([0, .045 * L, 0])
        base_t = oi.sq.tete[oi.sq.i["tete"]]
        d = (cib - base_t) / L
        return pose(oi, dz=-.085 * oi.patte + v, tangage=-6, tx=d[0], ty=d[1], tz=d[2] + v, t_lacet=152, t_tangage=14, t_roulis=16, paup=1, huppe=-24, q=-6,
                    pied_t=0, serre=6)
    anim("dormir", 4.0, f_dormir, transitions=dict(entree="repos"))

    def f_alerte(t):
        k = clef(t, [(0, 0), (.08, 1), (.88, 1), (1, 0)])
        v = saccade(t, [(0, 0), (.2, 40), (.45, -35), (.7, 12), (.9, 0)], .03)
        return pose(oi, dz=.035 * k, tangage=-14 * k, tz=.035 * k, tx=-.012 * k, t_lacet=v, huppe=30 * k, q=16 * k + 9 * pics(t, [.3, .36, .6, .66], .02))
    anim("alerte", 2.2, f_alerte)

    def f_cri(t):
        c = pics(t, [.22, .50, .78], .10)
        return pose(oi, tz=.02 * c, t_tangage=-14 * c - 4, bec=30 * c, dos=-4 * c, huppe=22, q=12 * pics(t, [.24, .52, .8], .06), pli=1, dz=.012 * c)
    anim("cri", 1.2, f_cri, evenements=[(.22, "cri"), (.50, "cri"), (.78, "cri")])

    def f_chant(t):
        env = clef(t, [(0, 0), (.08, 1), (.86, 1), (1, 0)])
        notes = max(0., S(TAU * t * 9)) ** .5
        v = saccade(t, [(0, 0), (.3, 30), (.62, -28), (.9, 0)], .05)
        return pose(oi, tz=.02 * env, t_tangage=-34 * env - 6 * notes * env, t_lacet=v, bec=(8 + 22 * notes) * env, huppe=-4 * env, tangage=-6 * env,
                    q=-12 * env + 3 * notes * env, dz=.006 * notes * env)
    anim("chant", 3.0, f_chant, evenements=[(.08, "chant")])

    def f_parade(t):
        k = clef(t, [(0, 0), (.12, 1), (.88, 1), (1, 0)])
        fr = S(TAU * t * 24)
        sal = pics(t, [.34, .66], .10)
        return pose(oi, pli=1 - .50 * k, batt=(-26 + 9 * fr) * k, balai=18 * k, coude=14 * k, poignet=24 * k, etale=.8, q=(26 + 4 * fr) * k, q_eventail=26 * k,
                    tangage=-8 * k + 24 * sal, dz=-.02 * sal, t_tangage=-12 * k + 20 * sal, t_lacet=22 * S(TAU * t * 2) * k, huppe=24 * k, bec=14 * pics(t, [.2, .5, .8], .04))
    anim("parade", 2.6, f_parade, evenements=[(.2, "parade"), (.5, "parade"), (.8, "parade")])

    def f_bain(t):
        k = clef(t, [(0, 0), (.10, 1), (.84, 1), (1, 0)])
        e = S(TAU * t * 14) * k
        plonge = pics(t, [.22, .48, .72], .10)
        return pose(oi, dz=-.075 * k - .03 * plonge, tangage=18 * plonge, roulis=10 * e * (1 - plonge), tz=-.09 * plonge, t_tangage=34 * plonge, t_lacet=26 * e,
                    pli=1 - .55 * k, batt=34 * e - 6 * k, coude=24, poignet=40, etale=.85, q=14 * e + 8 * k, q_eventail=28 * k, huppe=-18 * k, pied_t=0)
    anim("bain", 2.8, f_bain, evenements=[(.22, "eclaboussure"), (.48, "eclaboussure"), (.72, "eclaboussure")])

    # ---------------- touché, mort (sans sang)
    def f_touche(t):
        k = clef(t, [(0, 0), (.16, 1), (.45, .45), (1, 0)])
        return pose(oi, dx=-.09 * k, dz=.05 * k, tangage=-22 * k, roulis=14 * k, tz=.015 * k, t_tangage=-26 * k, t_lacet=18 * k, pli=1 - .7 * k, batt=32 * k,
                    coude=22, poignet=36, huppe=26 * k, bec=30 * k, paup=1 if .1 < t < .3 else 0, q=-20 * k, q_eventail=20 * k)
    anim("touche", .55, f_touche, boucle=False, evenements=[(.1, "touche")], transitions=dict(vers="repos ou envol"))

    def f_mort(t):
        rz_ = clef(t, [(0, 0), (.14, -8), (.55, 92), (.66, 84), (.78, 90), (1, 90)])
        sol = .112 * g
        h = clef(t, [(0, 0), (.14, .08), (.55, sol - oi.Ctr[2] / L), (.66, sol + .02 - oi.Ctr[2] / L), (.78, sol - oi.Ctr[2] / L), (1, sol - oi.Ctr[2] / L)])
        lache = clef(t, [(0, 0), (.3, 0), (.7, 1), (1, 1)])
        return pose(oi, roulis=rz_, dz=h, tangage=clef(t, [(0, 0), (.14, -20), (.55, 26), (1, 28)]), pli=clef(t, [(0, 1), (.14, .25), (.55, .55), (.8, .75), (1, .75)]),
                    batt=clef(t, [(0, 0), (.14, 40), (.55, -12), (1, -14)]), coude=26, poignet=40, etale=.8, rentre=clef(t, [(0, 0), (.3, .5), (1, .62)]),
                    tz=-.06 * lache, tx=.01 * lache, t_roulis=rz_ * 1.0, t_tangage=42 * lache - 20 * pics(t, [.14], .12), bec=16 * lache, paup=1 if t > .5 else 0,
                    huppe=-22 * lache, q=-8 * lache)
    anim("mort", 1.4, f_mort, boucle=False, evenements=[(.14, "touche"), (.55, "chute")])
    return res
