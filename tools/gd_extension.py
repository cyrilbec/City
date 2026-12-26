"""Agrandissement du Garden District (lots G1 et G2, plan dans docs/GARDEN.md) : douze manoirs sur l'avenue prolongée, leurs jardins, trois
intérieurs visitables, le jardin public des Camélias et la vie des nouveaux îlots. Écrit les maillages gd_manoir_*, gd_vitrage_*,
gd_jardin_*, gd_int_manoir_*, gd_meub_manoir_*, gd_square*, matieres_garden3.json, gazon_garden3.json et ajouts_garden3.json.

    blender -b --factory-startup --python-exit-code 1 -P tools/gd_extension.py
"""
import json
import math
import random
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gd_lieux_base as T          # noqa: E402
import gd_abords                   # noqa: E402
import gd_interieur                # noqa: E402
import gd_manoirs as M             # noqa: E402
import gd_salons                   # noqa: E402

N = math.pi

# ------------------------------------------------------------------ les douze : (nom, x, côté, recul, plan)
F = T.VOLET_NOIR
MANOIRS = [
    # côté nord de l'avenue (on visite les trois qui ont « visite » : leurs portes regardent -y)
    ("dentelle", 137.0, 0, 9.0, dict(style="dentelle", W=14.0, D=11.5, G=2.6, mur=M.ROSE, trim=M.BOIS_BLANC, volet=F, fer=M.FONTE_NOIRE, plafond=M.PLAF_ROUGE,
                                     couronne="parapet", baies=("cintre", "cintre"), chaines=False, visite="rose", grille="gothique", jardin="statues")),
    ("paon", 162.5, 0, 9.0, dict(style="dentelle", W=15.0, D=11.5, G=3.0, mur=M.IVOIRE_E, volet=M.VOLET_SAPIN, fer=M.FONTE_NOIRE, plafond=M.PLAF_TEAL, toit=T.ARDOISE,
                                 couronne="croupe", lucarne="cintre", baies=("droit", "droit"), visite="nuit", grille="lances", jardin="vasques")),
    ("brique", 187.3, 0, 9.5, dict(style="colossal", W=16.0, D=11.0, G=3.0, mur=M.BRIQUE_P, volet=F, fer=M.FONTE_NOIRE, chapiteau="dorique", chaines=False,
                                   couronne="croupe", lucarne="cintre", baies=("cintre", "droit"), grille="lances", jardin="parterres")),
    ("italien", -137.0, 0, 8.6, dict(style="italien", W=14.0, D=11.5, G=3.0, mur=M.SAUGE_E, trim=M.BOIS_BLANC, volet=M.VOLET_SAPIN, plafond=M.PLAF_AZUR,
                                     couronne="belvedere", consoles=.62, baies=("cintre", "cintre"), visite="bal", grille="mais", jardin="palmiers")),
    ("rotonde", -163.0, 0, 8.6, dict(style="rotonde", W=12.0, D=11.0, G=2.4, mur=M.GRIS_PERLE, volet=M.VOLET_GRIS, clins=True, toit=M.ARD_VERTE, n=4, ip=1,
                                     couronne="pignons", baies=("droit", "fronton"), porte=M.PORTE_ROUGE, chaines=False, grille="volutes", jardin="vasques")),
    ("arcades", -187.3, 0, 9.0, dict(style="arcades", W=13.5, D=11.0, G=2.6, mur=M.BLANC_E, volet=M.VOLET_GRIS, clins=True, plafond=M.PLAF_AZUR, chaines=False,
                                     couronne="croupe", baies=("droit", "cintre"), grille="gothique", jardin="bassin")),
    # côté sud (mêmes maisons vues de l'avenue, retournées)
    ("perron", 137.0, 1, 8.0, dict(style="perron", W=13.0, D=10.5, G=2.8, Z0=2.4, H1=3.9, H2=3.6, mur=M.IVOIRE_E, volet=M.VOLET_SAPIN, fer=M.FONTE_NOIRE,
                                   couronne="croupe", baies=("cintre", "droit"), grille="volutes", jardin="parterres")),
    ("azur", 162.5, 1, 8.2, dict(style="dentelle", W=13.0, D=11.0, G=2.4, mur=M.BLEU_PALE, clins=True, volet=M.VOLET_GRENAT, fer=M.FER_BLANC, n=4, ip=1,
                                 couronne="croupe", baies=("capot", "capot"), porte=M.PORTE_ROUGE, chaines=False, grille="lances", jardin="bassin")),
    ("beurre", 187.3, 1, 8.0, dict(style="italien", W=13.0, D=11.0, G=2.8, mur=M.BEURRE, clins=True, volet=M.VOLET_SAPIN, toit=M.BARDEAU,
                                   couronne="belvedere", baies=("cintre", "fronton"), grille="lances", jardin="statues")),
    ("chaux", -137.0, 1, 8.4, dict(style="colossal", W=15.0, D=11.0, G=2.8, mur=M.BRIQUE_B, volet=M.VOLET_GRENAT, chapiteau="corinthien", chaines=False,
                                   couronne="parapet", fronton=True, baies=("fronton", "fronton"), porte=M.PORTE_ROUGE, grille="gothique", jardin="statues")),
    ("sauge", -163.0, 1, 8.0, dict(style="arcades", W=12.5, D=10.5, G=2.5, mur=M.SAUGE, clins=True, trim=M.BOIS_BLANC, volet=M.VOLET_GRENAT, plafond=M.PLAF_TEAL,
                                   toit=T.ARDOISE_BRUNE, couronne="pignons", chaines=False, baies=("droit", "droit"), grille="mais", jardin="palmiers")),
    ("corail", -187.3, 1, 8.4, dict(style="rotonde", W=12.0, D=10.5, G=2.4, mur=M.ROSE_CLAIR, volet=M.VOLET_SAPIN, toit=T.ARDOISE, n=4, ip=1,
                                    couronne="pignons", baies=("capot", "droit"), chaines=False, grille="lances", jardin="parterres")),
]
LARG = 24.6
NOMS_LIEUX = {"dentelle": ("La maison à la dentelle rose", "Trois arches de fonte par étage. La porte est ouverte."),
              "paon": ("La maison au paon", "Plafonds sarcelle, et un salon bleu nuit."),
              "italien": ("La villa au belvédère", "On danse parfois sous le lustre."),
              "brique": ("La maison de brique", "Colonnes blanches et lucarnes rondes."),
              "perron": ("La maison au double perron", "Deux volées de pierre et des glycines.")}

# ------------------------------------------------------------------ intérieurs
_i = lambda n, d, c=(.4, .4, .4): T.dessin(n, d, 1., .95, c, (.85, .85, .85))
PAPIERS = dict(nuit=_i("gd_int_nuit", "gd_papier_nuit", (.02, .03, .055)), rose=_i("gd_int_rose", "gd_papier_rose", (.45, .24, .22)),
               ivoire=_i("gd_int_ivoire", "gd_papier_ivoire", (.55, .47, .30)), sauge=_i("gd_int_sauge", "gd_papier_sauge", (.18, .24, .16)),
               paon=_i("gd_int_paon", "gd_papier_paon", (.02, .09, .10)))
THEMES = dict(rose=dict(MUR_HALL="ivoire", MUR_SALON="rose", MUR_MANGER="paon", MUR_CHAMBRE="rose", MUR_BUREAU="sauge"),
              bal=dict(MUR_HALL="sauge", MUR_SALON="ivoire", MUR_MANGER="rose", MUR_CHAMBRE="sauge", MUR_BUREAU="paon"),
              nuit=dict(MUR_HALL="nuit", MUR_SALON="nuit", MUR_MANGER="nuit", MUR_CHAMBRE="ivoire", MUR_BUREAU="paon"))


def interieur(nom, plan, theme, meubles):
    """gd_interieur avec les papiers du thème, et les pièces propres au salon bleu nuit ou à la salle de bal."""
    sauve = {k: getattr(T, k) for k in THEMES[theme]}
    salon, manger = gd_interieur._salon, gd_interieur._manger
    for k, v in THEMES[theme].items():
        setattr(T, k, PAPIERS[v])
    mur_lot, T.mur = T.mur, T.G["mur"]                        # gd_interieur attend le mur des maisons, pas celui des lots
    if theme == "nuit":
        gd_interieur._salon, gd_interieur._manger = gd_salons.salon_nuit, gd_salons.bar
    elif theme == "bal":
        gd_interieur._salon = gd_salons.salon_bal
    else:
        gd_interieur._salon = gd_salons.salon_rose
    try:
        return gd_interieur.interieur(T, nom, plan, meubles)
    finally:
        gd_interieur._salon, gd_interieur._manger, T.mur = salon, manger, mur_lot
        for k, v in sauve.items():
            setattr(T, k, v)


# ------------------------------------------------------------------ plantes grimpantes : (fleur, bout de galerie -1 ou 1 ou les deux, clôtures)
GRIMPANTES = dict(dentelle=("FL_BLANC", (-1,), False), paon=("FL_MAUVE", (1,), False), perron=("FL_MAUVE", (-1, 1), False), italien=(None, (), True),
                  arcades=("FL_MAUVE", (-1,), True), corail=("FL_ROSE", (1,), False), beurre=("FL_ROUGE", (), True), chaux=("FL_ROSE", (), True),
                  sauge=("FL_ROSE", (-1,), True), azur=("FL_BLANC", (1,), False), rotonde=(None, (), True))


def grimpantes(nom, S, plan, recul):
    """Glycines et bougainvillées : un pied qui monte au bout de la galerie et retombe en rideau, les mitoyennetés couvertes. Maillage au repère de la maison."""
    fleur, bouts, cloture = GRIMPANTES.get(nom, (None, (), False))
    g, V = random.Random(len(nom) * 131 + ord(nom[0])), T.Bois()
    f = getattr(T, fleur) if fleur else None
    W, Z1 = S["W"], plan["Z1"]
    for c in bouts:
        x = c * (W / 2 - .12)
        T.lierre(V, g, (x, -.16), (x, -.16), Z1 - .2, 0., 1100, f)                      # le pied, le long du dernier poteau
        T.lierre(V, g, (x, -.2), (x - c * 3.4, -.2), 1.0, Z1 - .45, 1300, f)            # le rideau sous le balcon
        T.lierre(V, g, (x, -.14), (x - c * 1.8, -.14), .55, Z1 + .75, 600, f)           # et sur le garde-corps de l'étage
    if cloture:
        for c in (-1, 1):
            x = c * (LARG / 2 - .2)
            T.lierre(V, g, (x, -recul + .9), (x, -.6), 1.25, .35, 1500, f or T.FL_ROSE)
    T.ecrit(f"gd_grimpe_{nom}_vegetation", V)
    return f"gd_grimpe_{nom}_vegetation"


# ------------------------------------------------------------------ pose
Q = dict(copies={}, boites=[], lampes=[], portes=[], maisons=[], vie={}, lieux=[], emprises=[])


def met(n, x, y, z=0., a=0., e=1.):
    Q["copies"].setdefault(n, []).append([round(float(x), 3), round(float(y), 3), round(float(z), 3), round(float(a), 4), round(float(e), 3)])


def repere(ox, oy, a):
    c, s = math.cos(a), math.sin(a)
    return lambda u, v: [round(ox + c * u - s * v, 3), round(oy + s * u + c * v, 3)]


def boites(L, ox, oy, a):
    P = repere(ox, oy, a)
    for q in L:
        r = list(q[:8]) + [0.] * (8 - len(q[:8]))
        Q["boites"].append([*P(r[0], r[1]), *[round(float(v), 4) for v in r[2:6]], round(float(r[6] + a), 4), round(float(r[7]), 4)])


def vie(sorte, **q):
    Q["vie"].setdefault(sorte, []).append(q)


def pose_lot(nom, ox, oy, a):
    """Lot construit par gd_lieux_base (jardins, square) : maillages, boîtes, lampes, vie, lieux."""
    L = T.lot(nom)
    P = repere(ox, oy, a)
    for m in L["modules"]:
        met(m, ox, oy, 0., a)
    for m, cps in L["copies"].items():
        for u, v, z, b, e in cps:
            met(m, *P(u, v), z, b + a, e)
    boites(L["boites"], ox, oy, a)
    for u, v, z, w, n in L["lampes"]:
        Q["lampes"].append(dict(p=[*P(u, v), z], w=w, n=n))
    for sorte, lst in L["vie"].items():
        for v in lst:
            v = dict(v)
            if "p" in v:
                v["p"] = [*P(v["p"][0], v["p"][1]), v["p"][2]]
            if "cap_rad" in v:
                v["cap_rad"] = round(v["cap_rad"] + a, 4)
            if "cap" in v:
                v["cap"] = round(v["cap"] + a, 4)
            if "pts" in v:
                v["pts"] = [P(p[0], p[1]) + list(p[2:]) for p in v["pts"]]
            Q["vie"].setdefault(sorte, []).append(v)


F_ = ["Female_Adult_%02d" % i for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17)]
H_ = ["Male_Adult_%02d" % i for i in (1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12, 13, 14, 15)]
_g = random.Random(77)


def qui(sexe=None):
    sexe = sexe or _g.choice("FFH")
    return (_g.choice(F_), "F") if sexe == "F" else (_g.choice(H_), "M")


def construit():
    meubles = gd_interieur.meubles(T)
    for k, (nom, x, cote, recul, S) in enumerate(MANOIRS):
        lot_ = "m_" + nom
        a, y0 = (0., 0.) if cote == 0 else (N, -24.7)
        P = repere(x, y0, a)
        plan = M.manoir("gd_manoir_" + nom, dict(S, visite=bool(S.get("visite"))), 101 + k)
        M.jardin("gd_jardin_" + nom, lot_, S, LARG, recul, plan["px"], 211 + k)
        pose_lot(lot_, x, y0, a)
        hx, hy = P(0, recul)
        H = lambda u, v: P(u, recul + v)
        met("gd_manoir_" + nom, hx, hy, 0, a), met(plan["vitrage"], hx, hy, 0, a)
        if nom in GRIMPANTES:
            met(grimpantes(nom, S, plan, recul), hx, hy, 0, a)
        boites(plan["boites"], hx, hy, a)
        (ex0, ey0), (ex1, ey1) = H(-plan["W"] / 2, 0), H(plan["W"] / 2, plan["D"])
        Q["emprises"].append([min(ex0, ex1), min(ey0, ey1), max(ex0, ex1), max(ey0, ey1)])
        for u, v, z, w in plan["lampes"]:
            Q["lampes"].append(dict(p=[*H(u, v), z], w=w, n="galerie"))
        d = plan["porte"]["p"]
        if plan["ouvert"]:
            I = interieur("gd_manoir_" + nom, plan, S["visite"], meubles)
            for n in I["mailles"]:
                met(n, hx, hy, 0, a)
            for n, cx, cy, cz, b, e in I["copies"]:
                met(n, *H(cx, cy), cz, b + a, e)
            boites(I["boites"], hx, hy, a)
            Q["lampes"].extend(dict(p=[*H(q["p"][0], q["p"][1]), q["p"][2]], w=q["w"], n=q["n"]) for q in I["lampes"])
            Q["portes"].append(dict(p=[*H(d[0], d[1]), d[2]], w=plan["porte"]["w"], maille=plan["porte"]["maille"]))
            (x0, yy0, _), (x1, yy1, z1) = I["boite"]
            Q["maisons"].append(dict(nom=nom, min=[*H(x0, yy0), 0.], max=[*H(x1, yy1), z1]))
            if "piano" in I["points"]:
                px_, py_, pz = I["points"]["piano"]
                vie("sons", nom="musique_piano_bar_0", p=[*H(px_, py_), pz], rayon=2.5, portee=13., vol=.5)
                bx, by, bz = I["points"]["piano_banc"]
                q, s = qui("F")
                vie("gens", perso=q, sexe=s, clip="sit_chair_idle_neutral_01", p=[*H(bx, by), bz], cap=round(math.pi / 2 + a, 4), lieu="piano")
        if S["style"] != "perron":
            met("gd_m_ceiling_fan", *H(plan["X"][0], S["G"] * .5), plan["Z1"] - .5)
        # fauteuils à bascule sur la galerie, une fois sur deux occupés
        if S["style"] not in ("italien",):
            for i, fx in enumerate(plan["fauteuils"]):
                p = [*H(fx, S["G"] - .85), plan["Z0"]]
                cap = round(-math.pi / 2 + a + _g.uniform(-.3, .3), 4)
                if (i + k) % 3 == 0:
                    q, s = qui()
                    vie("berceuses", p=p, cap=cap, perso=q, sexe=s, clip=_g.choice(("sit_chair_idle_neutral_01", "sit_chair_gestic_thoughtful", "sit_chair_idle_scratch_head")))
                else:
                    vie("berceuses", p=p, cap=cap, perso="", sexe="", clip="")
        if k in (2, 7):                                      # quelqu'un accoudé à l'étage
            q, s = qui("M")
            vie("gens", perso=q, sexe=s, clip="accoude_balcon_1", p=[*H(plan["X"][-2] + .9, .45), plan["Z1"]], cap=round(-math.pi / 2 + a, 4), lieu="galerie")
        if k in (0, 4, 9):
            vie("chats", p=[*H(plan["X"][-1] - .6, S["G"] - .5), plan["Z0"]], cap=round(-1.4 + a, 4), robe=("roux", "noir", "tigre")[k % 3], clip=("dort", "assis", "toilette")[k % 3])
        # pots au pied du perron, palmiers et bananiers du fond : modules de la ville
        g = random.Random(300 + k)
        for s in (-1, 1):
            if S["style"] != "perron":
                met(f"/Game/Ville/Modules/SM_pot_porte{g.randrange(4)}", *H(plan["px"] + s * 1.6, -.55), 0, a, 1.)
            met(f"/Game/Ville/Modules/SM_banana{g.randrange(3)}", *P(s * (LARG / 2 - 2.4), recul + S["G"] + 3.0), 0, g.uniform(0, 6.28), g.uniform(.9, 1.25))
        if nom in NOMS_LIEUX:
            titre, texte = NOMS_LIEUX[nom]
            Q["lieux"].append(dict(nom=titre, texte=texte, p=P(0, 3.0), cap_rad=round(math.pi / 2 + a, 4), id="m_" + nom))
    # le jardin public des Camélias, au nord-ouest
    gd_salons.square(T, "square")
    pose_lot("square", -162.0, 42.0, 0.)
    Q["lieux"].append(dict(nom="Le jardin des Camélias", texte="Un long miroir d'eau, un pavillon blanc et des bancs à l'ombre.", p=[-162.0, 43.0], cap_rad=math.pi / 2, id="square"))
    rue()


def rue():
    """Promeneurs, bêtes, véhicules et bruits des nouveaux îlots."""
    g = random.Random(78)

    def marcheur(pts, clip="marche", v=1.15, sexe=None, **k):
        p, s = qui(sexe)
        vie("marcheurs", perso=p, sexe=s, clip=clip, v=v, pts=pts, **k)

    for sx in (1, -1):
        R = lambda L: [[sx * x, y] for x, y in L]
        marcheur(R([[126, -2.7], [197, -2.7], [197, -1.3], [126, -1.3]]), decal=g.random())
        marcheur(R([[197, -2.6], [60, -2.6], [60, -1.4], [197, -1.4]]), clip="walk_stroll_02", v=.8, decal=g.random())
        marcheur(R([[195, -23.2], [126, -23.2], [126, -22.2], [195, -22.2]]), clip="walk_neutral_02", v=1.25, decal=g.random())
        marcheur(R([[60, -23.1], [196, -23.1], [196, -22.1], [60, -22.1]]), v=1.0, decal=g.random(), chien="labrador" if sx > 0 else "shiba")
        marcheur(R([[60, 31.3], [196, 31.3], [196, 32.0], [60, 32.0]]), decal=g.random(), sac=True)
        marcheur(R([[113.3, -50], [113.3, 28], [114.0, 28], [114.0, -50]]), clip="walk_stroll_02", v=.85, decal=g.random())
    # le jardin des Camélias : un tour du miroir d'eau, des promeneurs, un jardinier, un peintre
    marcheur([[-167.6, 43.4], [-156.4, 43.4], [-156.4, 64.1], [-167.6, 64.1]], clip="walk_stroll_02", v=.7, decal=.1)
    marcheur([[-156.0, 64.7], [-168.0, 64.7], [-168.0, 43.0], [-156.0, 43.0]], v=.95, decal=.5, chien="shiba")
    vie("gens", perso="Gardener_Male_01", sexe="M", clip="peint", p=[-171.5, 52.0, .02], cap=0.0, lieu="jardin")
    vie("gens", perso="Male_Adult_12", sexe="M", clip="peint", p=[-153.6, 58.5, .02], cap=round(math.pi, 4), lieu="jardin")
    V = Q["vie"]
    V.setdefault("pigeons", []).extend([[g.uniform(-166, -158), g.uniform(42.8, 44.2), .03] for _ in range(8)] + [[g.uniform(130, 142), g.uniform(-2.9, -1.0), .03] for _ in range(6)])
    V.setdefault("ecureuils", []).extend(dict(pts=[[x, -6.6, .1], [x + 3, -7.6, .05], [x + 6, -6.9, .1], [x + 2, -6.0, .1]]) for x in (-171, -132, 134, 172))
    V.setdefault("oiseaux", []).extend([[-160, -12, 15], [150, 6, 16], [-150, 55, 13]])
    vie("vehicules", genre="velo", v=3.3, z=-.14, pts=[[59.0, 34.2], [191.0, 34.2], [191.0, 37.8], [59.0, 37.8]], cycliste="Female_Adult_11")
    vie("vehicules", genre="caleche", v=1.8, z=-.14, pts=[[-62.0, -20.2], [-196.0, -20.2], [-196.0, -4.85], [-62.0, -4.85]], cocher="Male_Adult_15")
    for x in (-170, -130, 130, 170):
        vie("sons", nom="moqueur_0" if x % 40 else "tourterelle_0", p=[x + 3.0, 12.0, 5.0], rayon=4., portee=30., vol=.35)
    vie("sons", nom="carillon_vent_0", p=[137.0, 11.0, 3.6], rayon=1., portee=10., vol=.4)


def ceinture():
    """Arbres derrière les limites de la promenade : sans eux, la pelouse file jusqu'à l'horizon entre les maisons."""
    g = random.Random(79)
    for y, ecart, x1 in ((-75., 11.5, 226.), (-89., 15., 232.), (86., 12.5, 226.), (100., 17., 232.)):
        x = -x1
        while x < x1:
            met(g.choice(("chene5", "chene6")), x + g.uniform(-3, 3), y + g.uniform(-4, 4), -.3, g.uniform(0, 6.28), g.uniform(.72, 1.05))
            x += ecart + g.uniform(-2, 2)
    for x, y in ((-206, -44), (-205, -12), (-207, 18), (208, -42), (206, -10), (207, 20), (210, 48), (-212, 62), (212, 66)):
        met(g.choice(("chene5", "chene6")), x, y, -.3, g.uniform(0, 6.28), g.uniform(.8, 1.0))


def main():
    construit()
    ceinture()
    for k in ("gd_blanc", "gd_creme", "gd_brique", "gd_beton", "gd_pierre"):
        T.MATIERES.get(k, {}).setdefault("crasse", .55)
    for k, v in T.MATIERES.items():
        if k.startswith(("gd_enduit", "gd_clin", "gd_brique_", "gd_pierre_claire", "gd_boiserie_ivoire")):
            v["crasse"] = .28                                 # patine légère : des maisons entretenues
    deja = {}
    for f in ("matieres_garden.json", "matieres_garden2.json"):
        deja.update(json.loads((T.SORTIE / f).read_text(encoding="utf-8"))["matieres"])
    json.dump(dict(matieres={k: v for k, v in T.MATIERES.items() if k not in deja}, modules=T.FAITS), open(T.SORTIE / "matieres_garden3.json", "w"), indent=0)
    json.dump(Q, open(T.SORTIE / "ajouts_garden3.json", "w"))
    json.dump({k: v for k, v in T.GAZONS.items()}, open(T.SORTIE / "gazon_garden3.json", "w"), separators=(",", ":"))
    print("[gd3] herbe :", {k: len(v) for k, v in T.GAZONS.items()})
    print("[gd3] fini", sum(T.FAITS.values()), "faces,", len(Q["boites"]), "boîtes,", len(Q["lampes"]), "lampes", flush=True)


main()
