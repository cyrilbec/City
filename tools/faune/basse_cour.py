"""La poule et le grand héron : la chaîne des oiseaux (oiseau.py) avec leurs proportions, leurs robes et leurs mouvements propres.

Longueurs des fiches en fraction de L ; les silhouettes du cou sont des points (avant, haut) depuis le centre du corps.
"""
import math

import numpy as np

import commun as C
import familles
from anim_oiseau import axe_angle, battement, pose
from fiches_oiseaux import Robe, aplat, plumes_unies, tete, zone

L_, mel = C.lisse, C.melange
clef, pics, saccade, lisse = C.clef, C.pics, C.saccade, C.lisse
S, TAU = math.sin, 2 * math.pi


# ================================================================ robes
def corps_poule(base, dos, camail, ventre, grain=None):
    def f(c):
        rgb = aplat(c, base)
        rgb = zone(rgb, dos, L_(72, 45, c["th"]) * L_(.12, .02, c["s"]))
        rgb = zone(rgb, ventre, L_(105, 140, c["th"]))
        t = np.maximum(tete(c), L_(.105, .085, c["dc"]))                       # tête et camail
        rgb = zone(rgb, camail, t)
        flammes = L_(.35, .75, np.sin(c["y"] * 520 + 3 * np.sin(c["s"] * 90) + 2.6 * np.sin(c["s"] * 230 + c["y"] * 140))) * L_(-.6, .5, np.sin(c["s"] * 170 + c["y"] * 90)) * t * L_(.1, .6, c["fc"]) * L_(1.6, 2.3, c["dh"])
        flammes = flammes * L_(-.35, .55, np.sin(c["s"] * 520 + 4 * np.sin(c["y"] * 330)))          # mèches courtes, pas des rubans
        rgb = zone(rgb, tuple(v * .60 for v in camail), flammes * (.48 if not grain or grain[2] < .6 else 0.))          # pas de flammes sur la barrée
        if grain:
            coul, pas, force = grain
            q = np.sin(c["s"] * pas + 3 * np.sin(c["th"] * .11))
            if force < .6:                                                        # moucheture : des mèches, pas des rayures continues
                q = q - 1.2 * L_(.2, -.6, np.sin(c["s"] * 310 + c["th"] * .37) * np.sin(c["y"] * 290 + c["s"] * 70))
            if force < .6:
                rgb = zone(rgb, coul, L_(.0, .5, q) * force * (1 - tete(c)) * L_(1.6, 2.4, c["dh"]))
            else:                                                 # plumage barré : des barres courtes, plume par plume (continues, elles font un zèbre)
                rang = np.floor(c["th"] / 17.)
                plume = np.floor(c["s"] * 42 + .5 * rang)
                h = np.modf(np.abs(np.sin(plume * 12.9898 + rang * 78.233) * 43758.5453))[0]
                q = np.sin(c["s"] * pas * .9 + 6.283 * h + .9 * np.sin(c["th"] * .41 + 9 * h)) + .35 * np.sin(c["s"] * 1330 + c["th"] * 1.7) * np.sin(c["y"] * 1210)
                camail_ = np.maximum(tete(c), L_(.105, .085, c["dc"]))
                rgb = zone(rgb, coul, L_(-.15, .75, q) * force * (.75 + .25 * h) * (1 - camail_))
                kx, ky, kz = np.floor(c["hx"] * 6), np.floor(c["hy"] * 7), np.floor(c["hz"] * 13)          # tête et camail : petites taches courtes
                h2 = np.modf(np.abs(np.sin(kx * 12.9898 + ky * 37.719 + kz * 78.233) * 43758.5453))[0]
                rgb = zone(rgb, coul, L_(.45, .55, h2) * .55 * camail_)
        face = L_(.25, .55, c["hx"]) * L_(.52, .30, c["hz"]) * L_(-.75, -.45, c["hz"]) + L_(.55, .30, np.hypot(c["hx"] - .42, c["hz"] - .10))   # joue nue, rouge
        rgb = zone(rgb, (.72, .12, .09), np.clip(face, 0, 1) * L_(1.7, 1.45, c["dh"]))
        oreillon = L_(.24, .16, np.hypot(c["hx"] + .12, c["hz"] + .22)) * L_(.6, .8, c["hy"])
        return zone(rgb, (.88, .82, .74), oreillon)
    return f


def robe_poule(base, dos, camail, ventre, aile, queue, grain=None, barres=None, lisere=None):
    st = dict(base=aile, rachis=tuple(v * .5 for v in aile))
    if lisere:
        st["bord"] = lisere
    if barres:
        st["barres"] = barres
    q = dict(base=queue, rachis=tuple(min(1., v * 1.9 + .03) for v in queue), bord=tuple(min(1., v * 2.3 + .08) for v in queue), force_bord=.8)
    if barres:
        q["barres"] = barres
    couv = dict(base=dos, bord=tuple(min(1., v * 1.25) for v in dos))
    if barres:
        couv["barres"] = barres
    return Robe(corps_poule(base, dos, camail, ventre, grain), dict(prim=st, sec=st, tert=couv, couvg=couv, couvm=dict(base=dos, **({"barres": barres} if barres else {})), rectc=q, recte=q, sous=dict(base=ventre)),
                (.82, .66, .38), (.66, .50, .28), (.80, .62, .24), iris=(.80, .36, .06), paupiere=(.52, .40, .36), tour_oeil=(.70, .20, .14))


ROUSSE = robe_poule((.50, .22, .07), (.44, .17, .05), (.74, .42, .13), (.60, .32, .13), (.40, .17, .06), (.07, .075, .06), grain=((.34, .13, .04), 430, .24), lisere=(.62, .30, .10))
ROBES_POULE = {
    "barree": robe_poule((.45, .45, .47), (.38, .38, .41), (.46, .46, .48), (.52, .52, .53), (.42, .42, .45), (.20, .20, .23), grain=((.07, .07, .09), 390, .82),
                         barres=((.10, .10, .12), 9.0, .02)),
    "blanche": robe_poule((.90, .87, .80), (.88, .84, .75), (.93, .89, .76), (.92, .90, .84), (.86, .83, .76), (.90, .88, .82)),
    "noire": robe_poule((.055, .06, .058), (.045, .055, .05), (.07, .085, .065), (.06, .06, .062), (.04, .05, .048), (.03, .05, .045), lisere=(.07, .12, .09)),
}


def corps_heron(c):
    rgb = aplat(c, (.35, .40, .49))
    rgb = zone(rgb, (.27, .33, .43), L_(70, 40, c["th"]))
    rgb = zone(rgb, (.66, .66, .68), L_(100, 125, c["th"]))
    rayures = L_(.1, .6, np.sin(c["y"] * 380 + 2.5 * np.sin(c["s"] * 33))) * L_(115, 140, c["th"])
    rgb = zone(rgb, (.07, .07, .10), rayures * .85)
    rgb = zone(rgb, (.45, .25, .15), L_(.075, .048, c["dcu"]) * L_(95, 120, c["th"]))          # culottes rousses, la marque du grand héron
    # cou : gris mauve, gorge blanche rayée de noir sur le devant
    cou = L_(.075, .055, c["dc"]) * L_(.04, .14, c["fc"])
    rgb = zone(rgb, (.55, .52, .57), cou)
    devant = L_(.006, .016, c["av"]) * cou
    rgb = zone(rgb, (.88, .86, .84), devant)
    stries = L_(.2, .7, np.sin(c["y"] * 900 + 2 * np.sin(c["fc"] * 70))) * L_(.012, .004, np.abs(c["y"])) * devant
    rgb = zone(rgb, (.09, .07, .08), stries)
    rgb = zone(rgb, (.56, .30, .17), L_(.008, .022, c["av"]) * stries * .7)
    epaule = L_(.055, .032, np.hypot(c["s"] - .115, c["k"] - .015)) * L_(.045, .060, np.abs(c["y"]))
    rgb = zone(rgb, (.05, .05, .08), epaule)
    # tête : face blanche, large sourcil noir qui file vers la nuque, calotte claire au milieu
    t = tete(c)
    face = aplat(c, (.92, .91, .89))
    face = zone(face, (.56, .52, .57), L_(-.55, -.9, c["hz"]) * L_(.3, -.1, c["hx"]))
    sourcil = L_(.20, .34, c["hz"] + .10 * c["hx"]) * L_(.30, .46, c["hy"]) * L_(.75, .50, c["hx"])
    face = zone(face, (.04, .04, .06), sourcil)
    return mel(rgb, face, t)


def _st(base, **k):
    return dict(base=base, **k)


HERON = Robe(corps_heron, dict(
    prim=_st((.11, .13, .19), rachis=(.04, .04, .07)), sec=_st((.17, .21, .30), bord=(.29, .34, .43)), tert=_st((.34, .40, .50), bord=(.52, .56, .63)),
    couvg=_st((.30, .36, .47), bord=(.39, .45, .55)), couvm=_st((.32, .38, .49)), rectc=_st((.24, .30, .40)), recte=_st((.22, .28, .38)), sous=_st((.46, .50, .56))),
    (.93, .66, .20), (.78, .55, .22), (.20, .17, .12), iris=(.96, .80, .10), paupiere=(.62, .66, .66), tour_oeil=(.55, .60, .40))


# ================================================================ fiches
POULE = dict(
    id="poule", L=.42, bec=(.072, .046, .026, .35), hauteur=.43, inc=10., tete=.66, tete_xz=(.215, .325), oeil=1.0,
    profil=[(-.21, .035, .055, .066), (-.15, .015, .114, .120), (-.05, -.015, .145, .150), (.05, -.020, .148, .155), (.13, .000, .112, .122), (.19, .035, .072, .080)],
    cou_xz=[(.145, .085), (.185, .205)], cou_rayons=[.110, .094, .068, .058], cou_poids=.10,
    patte_pts=((-.02, -.07), (.075, -.165), (-.015, .150), (.030, .016), .068), tarse_rayons=[.022, .017, .020, .015, .021], doigts=((-36, .095), (0, .118), (36, .095), (180, .055)),
    grosseur_patte=1.05, cuisses=1.6, forme_queue="toit", queue=.235, queue_inc=-38., queue_pos=(-.19, .030), couv_queue=1.75,
    aile=.93, epaule=(.095, .055, .128), repli=(1.05, 1.12), plumage_lisse=True, queue_large=.040, prim_long=.78, couv_court=.55, duvet=3600, duvet_corps=.035, duvet_tete=.0095, duvet_large=.19, finesse=150, crete=.76,
    cou_formes=dict(
        bas=[(.145, .085), (.285, -.045), (.385, -.215)], haut=[(.145, .085), (.165, .235), (.185, .395)], rentre=[(.145, .085), (.165, .135), (.195, .185)],
        avant=[(.145, .085), (.280, .160), (.420, .185)], dos=[(.145, .085), (.095, .185), (.010, .160)]),
)

GRAND_HERON = dict(
    id="grand_heron", L=.98, bec=(.150, .036, .017, .0), hauteur=.545, inc=22., tete=.39, tete_xz=(.315, .440), oeil=1.1,
    profil=[(-.20, .012, .022, .024), (-.14, .004, .055, .056), (-.05, -.006, .078, .090), (.04, -.010, .082, .098), (.11, .000, .062, .075), (.16, .020, .038, .048)],
    cou_xz=[(.135, .075), (.200, .135), (.180, .230), (.188, .322), (.232, .400)], cou_rayons=[.064, .041, .027, .022, .021, .022, .028], cou_poids=.055,
    patte_pts=((-.03, -.050), (.048, -.125), (-.030, .250), (.020, .012), .052), tarse_rayons=[.0115, .0088, .0112, .0078, .0102], doigts=((-30, .095), (0, .118), (30, .095), (180, .072)),
    grosseur_patte=.78, cuisses=.62, forme_queue="droite", queue=.19, queue_inc=20., queue_pos=(-.19, .015), couv_queue=1.0,
    aile=1.22, epaule=(.10, .040, .062), repli=(1.0, .74), plumage_lisse=True, duvet=3500, scap_long=1.75, scap_large=.62, scap_forme="remige", duvet_corps=.030, duvet_tete=.0085, duvet_large=.16, finesse=200, aigrettes=True,
    replie=(-.50, .030, -.075),
    cou_formes=dict(
        tendu=[(.135, .075), (.158, .165), (.175, .258), (.192, .350), (.215, .440), (.275, .505)],
        guet=[(.135, .075), (.225, .085), (.300, .125), (.375, .160), (.460, .175), (.550, .165)],
        pique=[(.135, .075), (.230, .020), (.310, -.035), (.385, -.110), (.455, -.195), (.515, -.290)],
        vol=[(.135, .075), (.215, .035), (.275, .095), (.200, .140), (.215, .095), (.300, .115)],
        dort=[(.135, .075), (.190, .095), (.160, .160), (.095, .150), (.130, .115), (.215, .105)],
        repos=[(.135, .075), (.215, .120), (.180, .190), (.140, .235), (.170, .290), (.255, .292)],
        gobe=[(.135, .075), (.178, .155), (.188, .248), (.205, .340), (.218, .430), (.232, .522)],
        dos=[(.135, .075), (.190, .150), (.135, .215), (.055, .225), (-.005, .185), (-.035, .110)]),
)


# ================================================================ mouvements communs
def marche_pieds(t, pas, appui, leve, plie=40.):
    """Deux pieds alternés : -> réglages de pose ; pas : course du pied au sol (fraction de L)."""
    res = {}
    for c, dec in (("L", 0.), ("R", .5)):
        u = (t + dec) % 1.
        if u < appui:
            x, z, a = pas * (.5 - u / appui), 0., 0.
        else:
            v = (u - appui) / (1 - appui)
            x, z, a = pas * (-.5 + float(lisse(0, 1, v))), leve * S(math.pi * v), plie * S(math.pi * v)
        res.update({f"pied_dx_{c}": x, f"pied_dz_{c}": z, f"pied_t_{c}": a, f"serre_{c}": a * .8})
    return res


def env(t, a=.1, b=.9):
    """Monte puis redescend : 0 -> 1 (à a) ... 1 (à b) -> 0."""
    return float(clef(t, [(0, 0), (a, 1), (b, 1), (1, 0)]))


class Serie:
    def __init__(self, oi):
        self.oi, self.res = oi, []

    def __call__(self, nom, duree, f, boucle=True, vitesse=0., ev=(), eau=None, chasse=None, **transitions):
        a = C.Animation(nom, duree, f, boucle=boucle, vitesse=vitesse, evenements=ev, transitions=transitions or None)
        a.eau, a.chasse = eau, chasse
        self.res.append(a)
        return a


def vol(oi, t, **k):
    d = dict(pli=0., rentre=1., tangage=oi.inc - 5, t_tangage=4, q=-6)
    d.update(k)
    return pose(oi, **d)


# ================================================================ poule
def anims_poule(oi, fiche):
    L = oi.L
    A = Serie(oi)
    bas_z = -(.43 - .162)                                    # corps posé au sol

    def assise(k, **plus):
        """k : 0 debout, 1 couchée sur le ventre."""
        d = dict(dz=bas_z * k, patte_beta=-72 * k, pied_dx=.035 * k, tangage=-4 * k, q=-4 * k)
        d.update(plus)
        return d

    souffle = lambda t, n: .0045 * S(TAU * t * n)

    def repos(t):
        v = saccade(t, [(0, (0, 0, 0)), (.13, (38, 4, 9)), (.31, (44, -6, -14)), (.52, (-36, 8, 4)), (.70, (-52, -8, 18)), (.88, (-6, 0, -4))], .035)
        return pose(oi, t_lacet=v[0], t_tangage=v[1], t_roulis=v[2], tz=.006 * S(TAU * t * 3), dz=souffle(t, 7), q=4 * pics(t, [.2, .66], .03), paup=1 if .43 < t < .455 else 0)
    A("repos", 4.0, repos)

    def regarde(t):
        v = saccade(t, [(0, (0, 0, 0, 0)), (.18, (1, 55, 0, 16)), (.40, (1, -30, 8, -10)), (.62, (0, -60, -6, 20)), (.82, (0, 0, 0, 0))], .05)
        return pose(oi, formes={"haut": v[0] * .7}, t_lacet=v[1], t_tangage=v[2], t_roulis=v[3], dz=souffle(t, 5), q=10 * v[0])
    A("regarde", 3.2, regarde)

    def tete_marche(t, ampl):
        u = (t * 2) % 1.
        return ampl * (float(lisse(0, 1, min(1, u * 2.0))) - .5 - (u - .5))        # la tête se fixe puis bondit

    lp, ap = .34, .62

    def marche(t):
        return pose(oi, **marche_pieds(t, lp, ap, .085, 55), dz=-.014 + .011 * S(TAU * t * 2), roulis=4.5 * S(TAU * t), lacet=3 * S(TAU * t),
                    tx=tete_marche(t, .13), q=3 * S(TAU * t * 2), q_lacet=-8 * S(TAU * t), tangage=2)
    A("marche", .72, marche, vitesse=lp / ap * L / .72, ev=[(0., "pas"), (.5, "pas")])

    def course(t):
        return pose(oi, **marche_pieds(t, .50, .38, .17, 75), dz=-.045 + .03 * S(TAU * t * 2 + 1.2), roulis=6 * S(TAU * t), tangage=16, t_tangage=-8, formes={"avant": .75},
                    pli=.93, batt=4, q=10 + 4 * S(TAU * t * 2))
    A("course", .36, course, vitesse=.50 / .38 * L / .36, ev=[(0., "pas"), (.5, "pas")])

    def fuite(t):
        b = battement(t * 2, .55, 14)
        b.pop("etale"), b.pop("balai")
        return pose(oi, **marche_pieds(t, .52, .36, .19, 75), **b, dz=-.04 + .045 * S(TAU * t * 2), roulis=9 * S(TAU * t), lacet=7 * S(TAU * t), tangage=19, t_tangage=-12,
                    formes={"avant": .9}, pli=.34, etale=.75, q=16, q_eventail=16, bec=14 + 10 * pics(t, [.3, .8], .1))
    A("fuite", .34, fuite, vitesse=2.4, ev=[(0., "pas"), (.5, "pas"), (.1, "battement"), (.6, "battement"), (.3, "cri_alarme")])

    def vol_court(t):
        u = (t * 3) % 1.
        return vol(oi, t, **battement(u, 1.0, 6), dz=.05 * S(TAU * u + 1.2), rentre=.55, pied_dz=.12, formes={"avant": .6}, tangage=-4, q=8 + 8 * S(TAU * u), q_eventail=22, bec=12)
    A("vol_court", 3 / 5.5, vol_court, vitesse=4.5, ev=[(0., "battement"), (1 / 3, "battement"), (2 / 3, "battement"), (.2, "cri_alarme")])

    def envol(t):
        """Un saut et trois coups d'ailes : la poule monte d'environ un mètre (sur un ponton, une rambarde)."""
        ouvre = float(clef(t, [(0, 1), (.16, 1), (.27, 0), (1, 0)]))
        b = battement((t - .24) / .22, 1.1, 10) if t > .24 else dict(batt=20, balai=0, tors=0, coude=10, poignet=10, etale=1)
        return pose(oi, dz=float(clef(t, [(0, 0), (.16, -.14), (.30, .10), (.55, .45), (1, .62)])), dx=float(clef(t, [(0, 0), (.3, .06), (1, .5)])),
                    tangage=float(clef(t, [(0, 0), (.16, 16), (.32, -24), (.7, -16), (1, -6)])), pli=ouvre, rentre=float(clef(t, [(0, 0), (.24, 0), (.45, .7), (1, .6)])),
                    pied_dz=float(clef(t, [(0, 0), (.24, 0), (.36, .08), (1, .2)])), q=float(clef(t, [(0, 0), (.16, -14), (.35, 18), (1, 6)])), q_eventail=24 * (1 - ouvre),
                    formes={"avant": float(clef(t, [(0, 0), (.16, .3), (.4, .8), (1, .5)]))}, bec=20 * pics(t, [.3, .62], .08), **b)
    A("envol", 1.0, envol, False, ev=[(.18, "envol"), (.24, "battement"), (.46, "battement"), (.68, "battement"), (.90, "battement"), (.3, "cri_alarme")], de="repos ou fuite", vers="vol_court ou atterrissage")

    def atterrit(t):
        u = t * 3.6
        b = battement(u, float(clef(t, [(0, .9), (.7, .8), (1, .2)])), float(clef(t, [(0, 10), (.75, 30), (1, 6)])))
        b["balai"] += -20 * env(t, .3, .8)
        return pose(oi, dz=float(clef(t, [(0, .62), (.4, .28), (.72, .02), (.82, -.11), (1, 0)])), dx=float(clef(t, [(0, -.5), (.4, -.2), (.72, 0), (1, 0)])),
                    tangage=float(clef(t, [(0, -6), (.4, -26), (.72, -14), (.82, 14), (1, 0)])), pli=float(clef(t, [(0, 0), (.80, 0), (.96, 1), (1, 1)])),
                    rentre=float(clef(t, [(0, .6), (.45, .2), (.7, 0), (1, 0)])), pied_dz=float(clef(t, [(0, .25), (.45, .1), (.72, 0), (1, 0)])),
                    pied_dx=float(clef(t, [(0, 0), (.45, .10), (.72, 0), (1, 0)])), q=float(clef(t, [(0, 6), (.4, -20), (.8, 14), (1, 0)])), q_eventail=26 * env(t, .2, .8),
                    formes={"avant": .4 * (1 - t)}, **b)
    A("atterrissage", 1.0, atterrit, False, ev=[(.05, "battement"), (.33, "battement"), (.61, "battement"), (.75, "pas"), (.93, "caquet")], de="vol_court", vers="repos")

    def baisse(k):
        return dict(tangage=34 * k, dz=-.050 * k, t_tangage=50 * k, formes={"bas": k}, q=14 * k)

    def picorer(t):
        k = float(clef(t, [(0, 0), (.10, .78), (.60, .78), (.70, 0), (.84, 0), (.90, .78), (1, 0)]))
        coup = pics(t, [.17, .27, .41, .53, .93], .045)
        d = baisse(min(1., k + .26 * coup))
        d["bec"] = 17 * pics(t, [.15, .25, .39, .51, .91], .03) + 6 * pics(t, [.74, .78], .02)
        d["t_lacet"] = float(saccade(t, [(0, 0), (.21, 14), (.34, -12), (.47, 6), (.72, -46), (.80, 10), (.86, 0)], .035))
        return pose(oi, **d)
    A("picorer", 3.0, picorer, ev=[(.17, "picore"), (.27, "picore"), (.41, "picore"), (.53, "picore"), (.93, "picore"), (.75, "caquet")])

    def gratter(t):
        d = dict(dz=-.02, tangage=4)
        for c, t0 in (("R", .10), ("L", .26), ("R", .42)):
            u = (t - t0) / .13
            if 0 <= u <= 1:
                d[f"pied_dx_{c}"] = float(clef(u, [(0, 0), (.3, .11), (.7, -.20), (1, 0)]))
                d[f"pied_dz_{c}"] = float(clef(u, [(0, 0), (.3, .07), (.55, .0), (.75, .05), (1, 0)]))
                d[f"pied_t_{c}"] = float(clef(u, [(0, 0), (.4, -15), (.75, 60), (1, 0)]))
                d["roulis"] = (7 if c == "L" else -7) * S(math.pi * u)
                d["tangage"] = 4 + 10 * S(math.pi * u)
        k = float(clef(t, [(0, 0), (.56, 0), (.66, .85), (.90, .85), (1, 0)]))
        d.update(baisse(k + .22 * pics(t, [.72, .82], .04))) if k > 0 else None
        d["q"] = d.get("q", 0) + 8
        d["bec"] = 16 * pics(t, [.70, .80], .03)
        d["pied_dx"] = d.get("pied_dx", 0.)
        return pose(oi, **d)
    A("gratter", 3.2, gratter, ev=[(.19, "gratte"), (.35, "gratte"), (.51, "gratte"), (.72, "picore"), (.82, "picore")])

    def boire(t):
        k = float(clef(t, [(0, 0), (.14, 1), (.30, 1), (.48, -.28), (.72, -.28), (.88, 0), (1, 0)]))
        if k >= 0:
            d = baisse(k)
        else:
            d = dict(formes={"haut": -k * 2.2}, t_tangage=170 * k, tangage=16 * k)
        d["bec"] = 9 * pics(t, [.20, .26, .52, .58, .64], .018)
        return pose(oi, **d)
    A("boire", 2.4, boire, ev=[(.22, "gorgee"), (.56, "deglutit")])

    def toilette(t):
        a = float(clef(t, [(0, 0), (.08, 1), (.28, 1), (.36, 0), (1, 0)]))
        b = float(clef(t, [(0, 0), (.34, 0), (.44, 1), (.66, 1), (.74, 0), (1, 0)]))
        c = float(clef(t, [(0, 0), (.72, 0), (.80, 1), (.92, 1), (1, 0)]))
        fr = S(TAU * t * 24)
        return pose(oi, formes={"bas": .34 * a, "dos": b}, t_tangage=92 * a + 26 * b + 7 * fr * (a + b), t_lacet=148 * b + 6 * fr * b, roulis=-7 * c, t_roulis=-34 * c + 8 * S(TAU * t * 30) * c,
                    bec=11 * (a + b) * max(0, fr), pli_L=1 - .30 * b, batt_L=26 * b, poignet_L=40 * b, coude_L=18 * b,
                    rentre_R=0., pied_dz_R=(.22 + .025 * S(TAU * t * 30)) * c, pied_dx_R=.10 * c, pied_t_R=-45 * c, dz=-.025 * c, q=5 * fr * b, paup=1 if c > .9 else 0)
    A("toilette", 4.6, toilette, ev=[(.12, "plumes"), (.46, "plumes"), (.80, "plumes")])

    def ebroue(t):
        e = env(t, .2, .75)
        f = S(TAU * t * 13)
        return pose(oi, dz=-.03 * e, roulis=11 * e * f, t_roulis=18 * e * S(TAU * t * 13 - 1), t_lacet=16 * e * S(TAU * t * 13 - 2), pli=1 - .30 * e, batt=20 * e * f, coude=24, poignet=50,
                    q=12 * e * f + 8 * e, q_eventail=20 * e, q_lacet=16 * e * S(TAU * t * 13 - 2.6), formes={"rentre": .5 * e})
    A("ebroue", 1.6, ebroue, False, ev=[(.2, "plumes"), (.45, "plumes"), (.65, "plumes")], de="repos", vers="repos")

    def bain(t):
        k = env(t, .14, .84)
        e = S(TAU * t * 15) * env(t, .2, .8)
        d = assise(k)
        d.update(roulis=17 * S(TAU * t * 2) * k + 7 * e, t_lacet=40 * S(TAU * t * 3) * k, t_tangage=24 * k + 16 * pics(t, [.35, .62], .08), pli=1 - .5 * k, batt=22 * e - 8 * k,
                 coude=26, poignet=44, etale=.8, q=10 * e + 6 * k, q_eventail=24 * k, formes={"rentre": .3 * k, "bas": .25 * pics(t, [.35, .62], .1)}, pied_dx_L=.05 * k + .07 * e, pied_dz_L=.04 * max(0, e),
                 pied_dx_R=.05 * k - .07 * e, pied_dz_R=.04 * max(0, -e))
        return pose(oi, **d)
    A("bain_de_poussiere", 4.0, bain, ev=[(.22, "poussiere"), (.38, "poussiere"), (.54, "poussiere"), (.70, "poussiere"), (.46, "roucoule")])

    def couche(t):
        v = saccade(t, [(0, (0, 0)), (.22, (34, 0)), (.55, (-28, 6)), (.83, (0, 0))], .06)
        return pose(oi, **assise(1, formes={"rentre": .35}, t_lacet=v[0], t_tangage=v[1], dz=bas_z + souffle(t, 4), paup=1 if .40 < t < .47 else 0))
    A("couche", 5.0, couche, ev=[(.3, "roucoule")])

    def se_coucher(t):
        k = float(clef(t, [(0, 0), (.62, 1.04), (1, 1)]))
        return pose(oi, **assise(min(1.04, k), formes={"rentre": .35 * float(lisse(.3, 1, t))}, roulis=5 * S(math.pi * t * 3) * S(math.pi * t),
                                 pli=1 - .12 * pics(t, [.72], .2), batt=10 * pics(t, [.72], .2), q=-4 * k + 14 * pics(t, [.8], .2)))
    A("se_coucher", 1.3, se_coucher, False, ev=[(.6, "pose")], de="repos", vers="couche")

    def se_lever(t):
        k = float(clef(t, [(0, 1), (.7, -.04), (1, 0)]))
        return pose(oi, **assise(k, formes={"rentre": .35 * float(lisse(.6, 0, t)), "avant": .22 * pics(t, [.3], .3)}, tangage=11 * pics(t, [.35], .35), q=8 * pics(t, [.7], .25)))
    A("se_lever", .9, se_lever, False, ev=[(.5, "caquet")], de="couche", vers="repos")

    def dormir(t):
        v = souffle(t, 2) * 1.6
        d = assise(1, formes={"rentre": 1.0}, t_tangage=24, t_roulis=8, paup=1, huppe=-10, q=-14, dz=bas_z + v, tz=v - .02, pli=.98)
        return pose(oi, **d)
    A("dormir", 4.0, dormir, ev=[(.5, "roucoule")], entree="se_coucher")

    def perche(t):
        """Sur une rambarde, une traverse : les doigts serrent, le ventre couvre les pattes."""
        v = souffle(t, 2) * 1.6
        return pose(oi, dz=-.17 + v, patte_beta=-48, serre=26, formes={"rentre": .9}, t_tangage=20, paup=1, q=-20, tangage=-6)
    A("perchoir_dort", 4.0, perche, entree="atterrissage")

    def alerte(t):
        k = env(t, .07, .9)
        v = saccade(t, [(0, 0), (.2, 36), (.44, -30), (.70, 14), (.9, 0)], .03)
        return pose(oi, formes={"haut": k}, tangage=-12 * k, dz=.02 * k, t_lacet=v, q=16 * k + 8 * pics(t, [.3, .36, .62, .68], .02), huppe=8 * k)
    A("alerte", 2.4, alerte, ev=[(.12, "alarme_basse"), (.55, "alarme_basse")])

    def caquet(t):
        c = pics(t, [.12, .26, .40, .72], .055)
        return pose(oi, formes={"haut": .15 + .65 * c}, t_tangage=-24 * c, tx=.02 * c, bec=34 * c, dz=.012 * c, q=16 * c)
    A("caquet", 2.0, caquet, ev=[(.12, "caquet"), (.26, "caquet"), (.40, "caquet"), (.72, "caquet")])

    def cri(t):
        k = env(t, .08, .92)
        c = pics(t, [.2, .5, .8], .13)
        return pose(oi, formes={"haut": .8 * k}, tangage=-18 * k, t_tangage=-24 * c - 6, bec=42 * c, pli=1 - .25 * c, batt=14 * c, coude=18, q=18 * k, huppe=12 * k)
    A("cri_alarme", 1.5, cri, ev=[(.2, "cri_alarme"), (.5, "cri_alarme"), (.8, "cri_alarme")])

    def ponte(t):
        k = env(t, .05, .95)
        notes = pics(t, [.10, .20, .30, .40], .04)
        fin = pics(t, [.62], .12)
        return pose(oi, **marche_pieds(t * 3 % 1., .12 * k, .65, .05 * k), formes={"haut": .5 * k + .4 * fin}, tangage=-10 * k, t_tangage=-10 * notes - 34 * fin, bec=22 * notes + 40 * fin, q=10 * k)
    A("chant_de_ponte", 3.0, ponte, ev=[(.10, "caquet"), (.20, "caquet"), (.30, "caquet"), (.40, "caquet"), (.62, "chant_ponte")])

    def soumise(t):
        """Quelqu'un tend la main au-dessus : elle s'aplatit, ailes écartées — c'est là qu'on peut la prendre."""
        k = env(t, .18, .82)
        fr = S(TAU * t * 17) * pics(t, [.5], .25)
        return pose(oi, dz=(bas_z + .06) * k + .006 * fr, patte_beta=-50 * k, tangage=6 * k, pli=1 - .42 * k, batt=-10 * k + 4 * fr, balai=4 * k, coude=12, poignet=26, etale=.75,
                    formes={"rentre": .55 * k}, q=-10 * k + 6 * fr, pied_dx_L=.02 * k, pied_dx_R=.02 * k)
    A("soumission", 2.4, soumise, ev=[(.25, "roucoule")], entree="repos", vers="porte ou repos")

    def mange_main(t):
        """Picore dans la main tendue d'un accroupi (grain à 22 cm du sol)."""
        k = env(t, .12, .9)
        coup = pics(t, [.24, .40, .56, .72], .05)
        return pose(oi, formes={"avant": k, "bas": .26 * coup}, tangage=6 * k + 10 * coup, t_tangage=18 * k + 34 * coup, bec=15 * pics(t, [.22, .38, .54, .70], .03),
                    t_lacet=float(saccade(t, [(0, 0), (.3, 12), (.47, -10), (.63, 6), (.84, 34), (.93, 0)], .035)), q=8 * k)
    A("manger_dans_la_main", 3.0, mange_main, ev=[(.24, "picore"), (.40, "picore"), (.56, "picore"), (.72, "picore"), (.86, "roucoule")], de="repos", vers="repos")

    def porte(t):
        """Tenue contre soi, à deux mains : ailes serrées, pattes pendantes. Origine inchangée : le jeu place les mains au point « prise »."""
        v = saccade(t, [(0, (0, 0)), (.2, (34, -6)), (.5, (-30, 4)), (.8, (0, 0))], .05)
        gigote = pics(t, [.65], .06) * S(TAU * t * 18)
        return pose(oi, dz=souffle(t, 6), formes={"rentre": .3}, t_lacet=v[0], t_tangage=v[1], rentre=.25, pied_dz=.11 + .03 * gigote, patte_beta=-42, pied_t=25, serre=28, q=6 * gigote, pli=1 - .12 * abs(gigote),
                    batt=30 * gigote)
    A("porte", 4.0, porte, ev=[(.3, "roucoule"), (.65, "battement")])

    def touche(t):
        k = float(clef(t, [(0, 0), (.15, 1), (.45, .5), (1, 0)]))
        return pose(oi, dx=-.08 * k, dz=.10 * k, tangage=-20 * k, roulis=12 * k, formes={"rentre": .4 * k}, t_tangage=-28 * k, t_lacet=20 * k, pli=1 - .8 * k, batt=36 * k, coude=20,
                    poignet=32, bec=34 * k, q=-16 * k, q_eventail=22 * k, rentre=.4 * k, pied_dz=.08 * k, paup=1 if .1 < t < .3 else 0)
    A("touche", .65, touche, False, ev=[(.08, "cri_alarme"), (.1, "plumes")], vers="fuite")

    def mort(t):
        r_ = float(clef(t, [(0, 0), (.16, -10), (.55, 92), (.66, 82), (.80, 88), (1, 88)]))
        sol = .132 - .43
        h = float(clef(t, [(0, 0), (.16, .10), (.55, sol), (.66, sol + .035), (.80, sol), (1, sol)]))
        lache = float(clef(t, [(0, 0), (.35, 0), (.75, 1), (1, 1)]))
        spasme = S(TAU * t * 9) * pics(t, [.66], .2)
        return pose(oi, roulis=r_, dz=h, tangage=float(clef(t, [(0, 0), (.16, -16), (.55, 8), (1, 10)])), pli=float(clef(t, [(0, 1), (.16, .2), (.55, .55), (.82, .94), (1, .96)])),
                    batt=float(clef(t, [(0, 0), (.16, 46), (.55, -14), (1, -24)])) + 8 * spasme, coude=26, poignet=40, etale=.8, rentre=.35 * lache, pied_dx=.06 * lache + .04 * spasme,
                    formes={"avant": .9 * lache}, tz=-.05 * lache, t_roulis=r_, t_tangage=30 * lache, bec=16 * lache, paup=1 if t > .6 else 0, q=-10 * lache)
    A("mort", 1.6, mort, False, ev=[(.12, "cri_alarme"), (.55, "chute"), (.62, "plumes")], chasse="a_decider")
    return A.res


# ================================================================ grand héron
REPLIEE = dict(pied_dz_R=.385, pied_dx_R=-.045, pied_t_R=78, serre_R=85)          # une patte rentrée sous le ventre

def anims_heron(oi, fiche):
    L = oi.L
    A = Serie(oi)
    souffle = lambda t, n: .002 * S(TAU * t * n)

    def repos(t):
        v = saccade(t, [(0, (0, 0)), (.22, (34, -3)), (.50, (-20, 5)), (.74, (-44, 0)), (.92, (0, 0))], .07)
        return pose(oi, formes={"repos": .35}, t_lacet=v[0], t_tangage=v[1] + 4, dz=souffle(t, 5), q=2 * pics(t, [.4], .05), paup=1 if .61 < t < .63 else 0)
    A("repos", 6.0, repos)

    def une_patte(t):
        v = saccade(t, [(0, 0), (.3, 26), (.6, -18), (.85, 0)], .09)
        return pose(oi, formes={"repos": 1.}, t_lacet=v, t_tangage=6, **REPLIEE, roulis=-5, dz=souffle(t, 4) - .006, paup=1 if .7 < t < .74 else 0, q=-4)
    A("repos_une_patte", 6.0, une_patte)

    def guet(t):
        """Immobile dans l'eau, le cou tendu vers l'avant : seuls l'oeil et de minuscules oscillations."""
        s_ = pics(t, [.35, .8], .12)
        return pose(oi, formes={"guet": .72 + .12 * s_}, tangage=8, t_tangage=24 + 4 * s_, t_roulis=2 * S(TAU * t * 2), cou_lat=.012 * S(TAU * t * 2) * pics(t, [.6], .2), dz=-.012)
    A("guet", 5.0, guet)

    def marche(t):
        u = (t * 2) % 1.
        return pose(oi, **marche_pieds(t, .42, .66, .16, 45), dz=-.008 + .006 * S(TAU * t * 2), roulis=2.0 * S(TAU * t), formes={"repos": .35},
                    tx=.075 * (float(lisse(0, 1, min(1, u * 1.8))) - .5 - (u - .5)), q=2 * S(TAU * t * 2), tangage=2)
    A("marche", 1.4, marche, vitesse=.42 / .66 * L / 1.4, ev=[(0., "pas"), (.5, "pas")])

    def marche_guet(t):
        """Pas lent d'affût : le pied sort de l'eau, doigts serrés, et y rentre sans bruit."""
        return pose(oi, **marche_pieds(t, .34, .70, .22, 62), dz=-.02, tangage=10, formes={"guet": .55}, t_tangage=24, roulis=1.2 * S(TAU * t))
    A("marche_guet", 2.6, marche_guet, vitesse=.34 / .70 * L / 2.6, ev=[(0., "pas_eau"), (.5, "pas_eau")])

    def peche(t):
        g = float(clef(t, [(0, 0), (.16, 1), (.36, 1), (.44, .12), (1, 0)]))
        p = float(clef(t, [(0, 0), (.36, 0), (.42, 1), (.50, 1), (.60, .12), (.70, 0), (1, 0)]))
        arme = pics(t, [.355], .035)
        avale = float(clef(t, [(.60, 0), (.72, 1), (.86, 1), (1, 0)]))
        repos_ = float(clef(t, [(0, .35), (.12, 0), (.88, 0), (1, .35)]))
        return pose(oi, formes={"guet": max(0., g - p) * .8 - .25 * arme, "pique": p, "gobe": avale * .9, "repos": repos_ + .5 * arme},
                    tangage=8 * g + 26 * p - 6 * avale, dz=-.012 * g - .055 * p, t_tangage=24 * g * (1 - p) + 50 * p - 62 * avale + 14 * pics(t, [.66, .72, .78], .02),
                    bec=14 * pics(t, [.40], .03) + 9 * float(clef(t, [(.43, 0), (.47, 1), (.70, 1), (.74, 0)])) + 30 * pics(t, [.77], .05), t_roulis=28 * pics(t, [.56, .62], .04),
                    q=8 * p, pli=1 - .06 * p, pied_dx_L=.08 * g, pied_dx_R=-.03 * g)
    A("peche", 5.0, peche, False, ev=[(.385, "frappe"), (.425, "eclaboussure"), (.52, "eclaboussure"), (.77, "gobe")], de="guet", vers="repos")

    def boire(t):
        k = float(clef(t, [(0, 0), (.18, 1), (.34, 1), (.52, 0), (1, 0)]))
        h = float(clef(t, [(.40, 0), (.56, 1), (.78, 1), (.92, 0)]))
        return pose(oi, formes={"pique": k, "gobe": h, "repos": .35 * (1 - k) * (1 - h)}, tangage=24 * k - 4 * h, dz=-.05 * k, t_tangage=44 * k - 56 * h, bec=12 * pics(t, [.24, .30, .60, .66], .02))
    A("boire", 3.6, boire, ev=[(.24, "eau_bec"), (.62, "deglutit")])

    def toilette(t):
        a = float(clef(t, [(0, 0), (.10, 1), (.28, 1), (.38, 0), (1, 0)]))
        b = float(clef(t, [(0, 0), (.36, 0), (.48, 1), (.70, 1), (.78, 0), (1, 0)]))
        c = float(clef(t, [(0, 0), (.76, 0), (.84, 1), (.92, 1), (1, 0)]))
        fr = S(TAU * t * 30)
        return pose(oi, formes={"repos": .35 * (1 - max(a, b, c)) + 1.0 * a + .5 * c, "dos": .54 * b}, t_tangage=58 * a + 8 * b + 6 * fr * (a + b), t_lacet=82 * b + 5 * fr * b,
                    tz=-.04 * a, t_roulis=-30 * c, pli_L=1 - .22 * b, batt_L=24 * b, poignet_L=30 * b, bec=9 * (a + b) * max(0, fr),
                    pied_dz_R=(.36 + .02 * S(TAU * t * 36)) * c, pied_dx_R=.16 * c, pied_t_R=-40 * c, roulis=-5 * c, q=3 * fr * b)
    A("toilette", 6.0, toilette, ev=[(.14, "plumes"), (.54, "plumes"), (.84, "plumes")])

    def ebroue(t):
        e = env(t, .2, .75)
        f = S(TAU * t * 10)
        return pose(oi, formes={"repos": .6 * e + .35 * (1 - e)}, roulis=7 * e * f, t_roulis=14 * e * S(TAU * t * 10 - 1), t_lacet=12 * e * S(TAU * t * 10 - 2), pli=1 - .24 * e, batt=16 * e * f,
                    coude=22, poignet=44, q=10 * e * f, q_eventail=18 * e, huppe=20 * e)
    A("ebroue", 1.8, ebroue, False, ev=[(.2, "plumes"), (.45, "plumes"), (.65, "plumes")], de="repos", vers="repos")

    def dormir(t):
        v = souffle(t, 2) * 2
        return pose(oi, formes={"dort": 1.}, t_tangage=18, paup=1, **REPLIEE, roulis=-5, dz=v - .03, q=-6, pli=.99)
    A("dormir", 5.0, dormir, entree="repos_une_patte")

    def alerte(t):
        k = env(t, .08, .9)
        v = saccade(t, [(0, 0), (.24, 38), (.5, -30), (.76, 8), (.9, 0)], .05)
        return pose(oi, formes={"tendu": k, "repos": .35 * (1 - k)}, tangage=-9 * k, dz=.01 * k, t_lacet=v, t_tangage=-2, huppe=14 * k)
    A("alerte", 3.0, alerte)

    def cri(t):
        k = env(t, .08, .9)
        c = pics(t, [.24, .52, .80], .10)
        return pose(oi, formes={"tendu": .55 * k, "guet": .25 * c, "repos": .35 * (1 - k)}, t_tangage=-16 * c, bec=34 * c, pli=1 - .08 * c, batt=8 * c, huppe=18 * k, q=8 * c)
    A("cri", 2.2, cri, ev=[(.24, "cri"), (.52, "cri"), (.80, "cri")])

    def parade(t):
        """Parade : le cou se tend vers le ciel, aigrettes dressées, les ailes s'entrouvrent, puis claquements de bec vers l'avant."""
        k = float(clef(t, [(0, 0), (.14, 1), (.46, 1), (.58, 0), (1, 0)]))
        g = float(clef(t, [(.50, 0), (.62, 1), (.90, 1), (1, 0)]))
        clac = pics(t, [.66, .74, .82], .02)
        return pose(oi, formes={"gobe": k, "guet": g * .8, "repos": .35 * (1 - k) * (1 - g)}, t_tangage=-66 * k + 8 * g, pli=1 - .30 * k, batt=-6 * k, coude=20, poignet=24, etale=.9,
                    huppe=30 * k, q=14 * k + 8 * g, q_eventail=16 * k, bec=18 * g * (1 - clac) + 6 * k, dz=-.02 * g, tangage=6 * g, cou_lat=.03 * S(TAU * t * 3) * k)
    A("parade", 4.6, parade, ev=[(.2, "parade"), (.66, "claque_bec"), (.74, "claque_bec"), (.82, "claque_bec")])

    def envol(t):
        """Il se ramasse, bondit, et les grandes ailes tirent : près d'un mètre et demi au-dessus, les pattes traînent."""
        ouvre = float(clef(t, [(0, 1), (.10, 1), (.22, 0), (1, 0)]))
        b = battement((t - .20) / .28, 1.05, 12) if t > .20 else dict(batt=42, balai=0, tors=0, coude=14, poignet=14, etale=1)
        neck = float(clef(t, [(0, 0), (.25, 0), (.75, 1), (1, 1)]))
        return pose(oi, dz=float(clef(t, [(0, 0), (.14, -.10), (.28, .06), (.55, .50), (1, 1.35)])), dx=float(clef(t, [(0, 0), (.28, .08), (1, 1.1)])),
                    tangage=float(clef(t, [(0, 0), (.14, 22), (.34, -8), (.7, 6), (1, oi.inc - 8)])), pli=ouvre, rentre=float(clef(t, [(0, 0), (.26, 0), (.80, .9), (1, 1)])),
                    pied_dz=float(clef(t, [(0, 0), (.26, 0), (.45, .28), (1, .3)])), pied_dx=float(clef(t, [(0, 0), (.26, 0), (1, -.1)])), pied_t=float(clef(t, [(0, 0), (.3, 30), (1, 50)])),
                    formes={"guet": float(clef(t, [(0, .2), (.18, .8), (.35, .7), (.7, 0)])), "vol": neck}, t_tangage=float(clef(t, [(0, 8), (.2, 14), (1, 4)])),
                    q=float(clef(t, [(0, 0), (.14, -10), (.35, 12), (1, -4)])), q_eventail=16 * (1 - ouvre), bec=22 * pics(t, [.34], .08), **b)
    A("envol", 1.8, envol, False, ev=[(.14, "envol"), (.20, "battement"), (.34, "cri"), (.48, "battement"), (.76, "battement"), (.22, "eclaboussure")], de="alerte ou guet", vers="vol_battu")

    def vol_battu(t):
        u = (t * 2) % 1.
        b = battement(u, .82, 4)
        return vol(oi, t, **b, formes={"vol": 1.}, dz=.028 * S(TAU * u + 1.3), q=-4 + 3 * S(TAU * u), t_tangage=4, pied_t=60)
    A("vol_battu", 2 / 2.1, vol_battu, vitesse=8.5, ev=[(0., "battement"), (.5, "battement")])

    def plane(t):
        return vol(oi, t, formes={"vol": 1.}, batt=7 + 2.5 * S(TAU * t), balai=4, coude=6, poignet=10, etale=1., tors=2 * S(TAU * t * 2), roulis=5 * S(TAU * t), q_eventail=12,
                   q=-3 + 2 * S(TAU * t * 2), dz=.008 * S(TAU * t), t_lacet=8 * S(TAU * t), pied_t=60)
    A("vol_plane", 3.0, plane, vitesse=7.5)

    def atterrit(t):
        u = t * 3.4
        b = battement(u, float(clef(t, [(0, .6), (.3, 1.0), (.8, .8), (1, .2)])), float(clef(t, [(0, 8), (.5, 22), (.8, 30), (1, 6)])))
        frein = env(t, .3, .72)
        b["balai"] += -22 * frein
        b["tors"] += -18 * frein
        return pose(oi, dz=float(clef(t, [(0, 1.25), (.35, .65), (.72, .09), (.83, -.085), (1, 0)])), dx=float(clef(t, [(0, -1.3), (.35, -.55), (.72, -.04), (1, 0)])),
                    tangage=float(clef(t, [(0, oi.inc - 8), (.35, -10), (.68, -20), (.83, 14), (1, 0)])), pli=float(clef(t, [(0, 0), (.82, 0), (.98, 1), (1, 1)])),
                    rentre=float(clef(t, [(0, 1), (.30, .55), (.60, 0), (1, 0)])), pied_dz=float(clef(t, [(0, .45), (.35, .26), (.72, 0), (1, 0)])),
                    pied_dx=float(clef(t, [(0, -.20), (.4, .18), (.72, 0), (1, 0)])), pied_t=float(clef(t, [(0, 50), (.4, -30), (.72, 0), (1, 0)])),
                    formes={"vol": float(clef(t, [(0, 1), (.3, .6), (.75, 0)])), "guet": .5 * pics(t, [.82], .15), "repos": .35 * float(lisse(.85, 1, t))},
                    q=float(clef(t, [(0, -4), (.35, -18), (.75, -22), (.86, 12), (1, 0)])), q_eventail=float(clef(t, [(0, 10), (.35, 30), (.75, 30), (1, 0)])), **b)
    A("atterrissage", 2.2, atterrit, False, ev=[(.12, "battement"), (.41, "battement"), (.70, "battement"), (.74, "pas"), (.76, "eclaboussure")], de="vol_plane", vers="repos")

    def touche(t):
        k = float(clef(t, [(0, 0), (.16, 1), (.48, .5), (1, 0)]))
        return pose(oi, dx=-.06 * k, dz=-.03 * k, tangage=-14 * k, roulis=12 * k, formes={"vol": .5 * k, "repos": .35 * (1 - k)}, t_tangage=-24 * k, t_lacet=24 * k, pli=1 - .55 * k, batt=34 * k,
                    coude=12, poignet=14, bec=36 * k, huppe=28 * k, q=-14 * k, pied_dz_R=.14 * k, paup=1 if .1 < t < .3 else 0)
    A("touche", .8, touche, False, ev=[(.08, "cri"), (.1, "plumes")], vers="envol")

    def mort(t):
        """Les pattes cèdent, il s'affaisse sur le flanc, le cou s'allonge au sol."""
        h0 = -.545
        h = float(clef(t, [(0, 0), (.14, .02), (.40, h0 * .55), (.68, h0 + .095), (.78, h0 + .12), (.90, h0 + .090), (1, h0 + .090)]))
        r_ = float(clef(t, [(0, 0), (.14, -6), (.40, 22), (.68, 88), (.80, 84), (.90, 89), (1, 89)]))
        lache = float(clef(t, [(0, 0), (.45, 0), (.85, 1), (1, 1)]))
        return pose(oi, roulis=r_, dz=h, tangage=float(clef(t, [(0, 0), (.14, -12), (.40, 10), (1, 4)])), patte_beta=float(clef(t, [(0, 0), (.40, -60), (.68, -30), (1, -20)])),
                    pli=float(clef(t, [(0, 1), (.14, .4), (.55, .5), (.85, .94), (1, .96)])), batt=float(clef(t, [(0, 0), (.14, 36), (.55, -8), (1, -22)])), coude=24, poignet=36, etale=.85,
                    rentre=float(clef(t, [(0, 0), (.45, 0), (.75, .55), (1, .55)])), formes={"guet": .95 * lache, "repos": .35 * (1 - lache)}, tz=-.16 * lache, t_roulis=r_, t_tangage=16 * lache,
                    bec=14 * lache, paup=1 if t > .7 else 0, huppe=-10 * lache, q=-6 * lache, pied_t=30 * lache)
    A("mort", 2.0, mort, False, ev=[(.10, "cri"), (.68, "chute"), (.72, "plumes")], chasse="a_decider")
    return A.res


# ================================================================ les bêtes
class BassCour(familles.BeteOiseau):
    def __init__(self, ident, params, robe, robes, anims, taille, nom):
        import fiches_oiseaux as F
        p = dict(params)
        self.fiche = F.Fiche(ident, "", nom, "", p.pop("L"), robe, p.pop("bec"), {k: v for k, v in p.items() if k != "id"}, saute=False)
        self.fiche.params["robes"] = robes
        self.oi = familles.Oiseau(self.fiche.dico())
        self.sq, self.taille = self.oi.sq, taille
        self.texture = 2048
        self._anims = anims
        self.ident = ident

    def animations(self):
        return self._anims(self.oi, self.fiche)

    def vues(self, ao):
        oi, L = self.oi, self.fiche.L
        H = oi.H
        if self.ident == "poule":
            c, D = oi.Ctr + np.array([0, 0, .02]) * L, 4.2 * L
            return [("profil", "repos", 0, (0, -1, .08), c, D), ("trois quarts avant", "repos", 0, (.75, -.65, .28), c, D), ("face", "repos", 0, (1, -.02, .12), c, D),
                    ("trois quarts arriere", "repos", 0, (-.7, .6, .45), c, D), ("tete", "repos", 0, (.45, -.9, .08), H + np.array([.01 * L, 0, -.01 * L]), 1.0 * L),
                    ("picorer", "picorer", 16, (0, -1, .10), c, D), ("dessus ailes ouvertes", None, 0, (.05, -.15, 1), c, 6.0 * L), ("vol", "vol_court", 2, (.8, -.6, .3), c, 5.4 * L),
                    ("pattes", "repos", 0, (.75, -.65, .25), np.array([.02 * L, 0, .10 * L]), 1.5 * L), ("aile de pres", "repos", 0, (.12, -1, .22), oi.Ctr, 1.6 * L), ("queue de pres", "repos", 0, (-.62, -.72, .30), oi.p(-.26, .04), 1.6 * L), ("dos", "repos", 0, (-.35, -.25, 1), oi.Ctr, 2.0 * L)]
        c, D = np.array([.05 * L, 0, .52 * L]), 4.4 * L
        return [("profil", "repos", 0, (0, -1, .06), c, D), ("trois quarts avant", "repos", 0, (.75, -.65, .22), c, D), ("face", "repos", 0, (1, -.02, .10), c, D),
                ("trois quarts arriere", "repos", 0, (-.7, .6, .35), c, D), ("tete", "repos", 0, (.30, -.95, .06), H + np.array([.05 * L, 0, -.02 * L]), 1.0 * L),
                ("guet", "guet", 0, (0, -1, .06), c, D), ("dessus ailes ouvertes", None, 0, (.02, -.12, 1), oi.Ctr, 7.6 * L), ("vol", "vol_battu", 4, (.35, -.93, .10), oi.Ctr, 6.6 * L),
                ("corps", "repos", 0, (.55, -.8, .2), oi.Ctr, 1.9 * L), ("aile de pres", "repos", 0, (.06, -1, .16), oi.Ctr, 1.1 * L), ("queue de pres", "repos", 0, (-.62, -.72, .30), oi.p(-.24, .0), 1.0 * L), ("dos", "repos", 0, (-.35, -.25, 1), oi.Ctr, 1.3 * L)]

    def cadre_anim(self):
        oi, L = self.oi, self.fiche.L

        def suivre(pose_, c):
            P = pose_.monde("bassin")[1]
            return np.array([P[0] + .05 * L, 0, c[2] + .6 * (P[2] - oi.Ctr[2])])
        if self.ident == "poule":
            return np.array([0, 0, .42 * L]), 5.4 * L, suivre
        return np.array([0, 0, .50 * L]), 6.0 * L, suivre

    def points(self):
        oi, L = self.oi, self.fiche.L
        r = lambda v: [round(float(x), 4) for x in v]
        d = dict(corps=dict(os="bassin", m=r(oi.Ctr), rayon_m=round(.15 * L, 4), usage="cible (chasse : voir référentiel)"),
                 dos=dict(os="poitrine", m=r(oi.p(.02, .14)), usage="caresse"), tete=dict(os="tete", m=r(oi.H), rayon_m=round(.06 * L, 4)),
                 bec=dict(os="tete", m=r(oi.bec_base + np.array([oi.f["bec"][0] * L, 0, 0])), usage="nourrir, picorer, frapper"),
                 pieds=dict(os="racine", m=[round(float(oi.patte_art["L"][3][0]), 4), 0, 0], usage="origine : sol, rambarde ou pilotis sous les doigts"))
        if self.ident == "poule":
            d["prise_d"] = dict(os="poitrine", m=r(oi.p(.0, .02, -.16)), usage="la tenir : main droite sur le flanc")
            d["prise_g"] = dict(os="poitrine", m=r(oi.p(.0, .02, .16)), usage="la tenir : main gauche sur le flanc")
        return d


def bete(ident):
    if ident == "poule":
        return BassCour(ident, POULE, ROUSSE, ROBES_POULE, anims_poule, .44, "poule")
    return BassCour(ident, GRAND_HERON, HERON, {}, anims_heron, 1.05, "grand héron")
