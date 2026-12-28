"""Gestes du personnage avec les objets du secteur d'essai (chaise, banc, table, seau, caisse, tonneau, lanterne, nasse,
pirogue et pagaie, porte). Python pur, même format que `armes_gestes.py` ; moteur : `gestes.py` et `gestes_animer.py`.

    python blender/objets_gestes.py          # lit data/modeles/secteur_bayou.json, écrit data/modeles/gestes_secteur.json

Images et animations : `blender/objets_gestes_animer.py`. Repère du personnage : x devant, y à sa gauche, z en haut."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gestes as G  # noqa: E402
from gestes import corps, geste, objet, sur  # noqa: E402

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(RACINE, "data", "modeles")
# personnage source des gestes : carrure proche de celle de l'ancien corps féminin (tête à 1,52 m, épaules à ±17 cm et 1,38 m) ; en jeu ses
# mains sont reportées telles quelles, un homme de 1,82 m lui faisait tendre et écarter les bras
PERSONNAGE = "Female_Adult_01"

# postures et prises propres aux objets, ajoutées au vocabulaire du moteur (sans modifier gestes.py)
G.POSTURES.update({
    "incline": {"bassin": (-.07, .955), "bascule": 6, "lacet": 0, "buste": 28, "pied_d": (-.06, -.14, None), "pied_g": (.06, .14, None), "genou": (1, 0, 0)},
    "plie": {"bassin": (-.16, .66), "bascule": 22, "lacet": 0, "buste": 36, "pied_d": (-.10, -.19, None), "pied_g": (.10, .19, None), "genou": (1, 0, .1)},
    "assis": {"bassin": (-.25, .575), "bascule": -4, "lacet": 0, "buste": 5, "pied_d": (.15, -.14, None), "pied_g": (.18, .14, None), "genou": (1, 0, .3)},
    "assis_bas": {"bassin": (-.04, .335), "bascule": 0, "lacet": 0, "buste": 12, "pied_d": (.60, -.11, None), "pied_g": (.56, .12, None), "genou": (.1, 0, 1)},
    "pas_avant": {"bassin": (.10, .91), "bascule": 0, "lacet": 0, "buste": 14, "pied_d": (.26, -.14, None), "pied_g": (-.20, .14, None), "genou": (1, 0, 0)},
    # ramasser une anse vers 0,40 m : moins profond que « penche » du moteur
    "ramasse": {"bassin": (-.13, .57), "bascule": 29, "lacet": -10, "buste": 56, "pied_d": (-.12, -.18, None), "pied_g": (.16, .17, None), "genou": (1, 0, .2)},
    "descend_barque": {"bassin": (-.12, .48), "bascule": 20, "lacet": 0, "buste": 42, "pied_d": (.22, -.13, None), "pied_g": (.26, .13, None), "genou": (1, 0, .4)},
    "incline_bas": {"bassin": (-.10, .88), "bascule": 10, "lacet": 0, "buste": 38, "pied_d": (-.06, -.14, None), "pied_g": (.06, .14, None), "genou": (1, 0, 0)},
    "souleve": {"bassin": (-.16, .49), "bascule": 37, "lacet": 0, "buste": 66, "pied_d": (-.08, -.19, None), "pied_g": (.08, .19, None), "genou": (1, 0, .2)},
    "a_genou_bas": {"bassin": (-.04, .42), "bascule": 10, "lacet": -18, "buste": 40, "pied_d": (-.44, -.13, .13), "pied_g": (.30, .17, None), "genou": (.6, 0, -.8)},
    "pousse_bas": {"bassin": (.08, .60), "bascule": 22, "lacet": 0, "buste": 58, "pied_d": (.22, -.16, None), "pied_g": (-.24, .14, None), "genou": (1, 0, .1)},
    # verser : un pied en avant, bassin reculé, pour que le récipient passe entre les bras sans toucher les cuisses
    "verse": {"bassin": (-.17, .73), "bascule": 22, "lacet": 0, "buste": 46, "pied_d": (-.30, -.17, None), "pied_g": (.20, .18, None), "genou": (1, 0, .2)},
    "tend_le_bras": {"bassin": (.15, .91), "bascule": 3, "lacet": 0, "buste": 15, "pied_d": (.36, -.14, None), "pied_g": (-.16, .14, None), "genou": (1, 0, 0)},
})
G.PRISES.update({
    "a_plat_d": ((1, .12, -.12), (0, 1, 0)), "a_plat_g": ((1, -.12, -.12), (0, -1, 0)),
    "sous_d": ((.15, 1, 0), (1, 0, 0)), "sous_g": ((.15, -1, 0), (1, 0, 0)),
    "pommeau_d": ((0, 1, -.25), (-1, 0, 0)), "pommeau_g": ((0, -1, -.25), (-1, 0, 0)),
    "bouton": ((1, .2, -.1), (0, .2, 1)),
    # poignées de corde au bout d'une caisse : doigts qui descendent sous la boucle, paume vers la caisse
    "corde_d": ((.55, .15, -.82), (.8, 0, .55)), "corde_g": ((.55, -.15, -.82), (.8, 0, .55)),
    # anse d'un objet tourné de 90 degrés tenu haut : main paume en bas, les doigts crochetés vers l'avant
    "anse_haute": ((0, -1, .35), (1, 0, 0)),
    "bout_g": ((0, -1, 0), (1, 0, 0)),           # main sous le bout de la nasse tournée en travers
    "sous_g90": ((-1, -.15, 0), (0, -1, 0)),      # main gauche sous le fond d'un seau tourné en travers
})


def ballant_d(t):
    """Main libre le long du corps, à peine écartée de la hanche (et de la jupe), coude presque tendu."""
    return corps(t, "cuisse_d", (.03, .012, 0), (.03, .07, -1), (1, .25, 0))


def ballant_g(t):
    return corps(t, "cuisse_g", (.03, -.012, 0), (.03, -.07, -1), (1, -.25, 0))


def V(r, nom):
    """Prise `nom` de l'objet, dans le repère de son GLB."""
    return list(r["tenue"]["prises"][nom]["m"])


BASCULES = (22, 28, 31, 38, 40, 48, 60, 68, 80)        # les angles utilisés ; le moteur, qui relit le JSON, doit les connaître
G.PRISES.update({f"manche_v{a}": ((0, -math.sin(math.radians(a)), -math.cos(math.radians(a))), (1, 0, 0)) for a in BASCULES})


def anse_(angle):
    """Poignée en travers (objet tourné de 90°) basculée de `angle` degrés : la main garde son orientation,
    c'est la barre de l'anse qui tourne dans le poing (sinon l'avant-bras se vrille)."""
    return f"manche_v{angle}" if angle else "manche"


def plus(a, b):
    return [x + y for x, y in zip(a, b)]


def base(r):
    """Le milieu de la base de l'objet (son pivot au sol), dans le repère du GLB."""
    return [-v for v in r["origine_glb_dans_sm_m"]]


def au_sol(t, r, x, y=0.0, z=0.0, rot=(0, 0, 0), allure="doux"):
    """L'objet posé : le milieu de sa base en (x, y, z) devant le personnage."""
    return objet(t, "monde", (x, y, z), rot, base(r), allure)


def cuisses(t, buste_x=0.24, z=.19):
    """Les deux mains posées sur le dessus des cuisses (assis) : par-dessus la jupe, qui fait 5 cm d'épaisseur en jeu."""
    return (corps(t, "bassin", (buste_x, -.10, z), (1, .18, -.14), (0, 1, 0), "repos"),
            corps(t, "bassin", (buste_x, .10, z), (1, -.18, -.14), (0, -1, 0), "repos"))


def mains(*cles):
    """[(droite, gauche), ...] -> deux listes."""
    return [c[0] for c in cles], [c[1] for c in cles]


def ev(t, nom, son=None):
    return [round(t, 3), nom, son]


# ------------------------------------------------------------------ sièges
def siege(r, assise, son):
    """S'asseoir, rester assis, se lever. `assise` : point du siège qui vient sous le bassin."""
    p = V(r, assise)
    pose = lambda t: objet(t, "monde", (-.27, 0, p[2] - base(r)[2]), (0, 0, 0), p)
    d1, g1 = mains((ballant_d(0), ballant_g(0)), cuisses(.75, .27), cuisses(1.3), cuisses(1.8))
    d2, g2 = mains(cuisses(0), cuisses(1.4, .24), cuisses(2.8, .21), cuisses(4.0))
    d3, g3 = mains(cuisses(0), cuisses(.5, .29), (ballant_d(1.5), ballant_g(1.5)))
    return [
        geste("s_asseoir", "S'asseoir", "Sit down", "assise", 1.8, objet_=[pose(0), pose(1.8)], droite=d1, gauche=g1,
              postures=[(0, "debout"), (.55, "plie"), (1.25, "assis"), (1.8, "assis")], tete=[(0, 0, 0, 0), (.4, 14, -12, 0), (1.2, 0, 0, 0)],
              evenements=[ev(1.2, "assis", son)]),
        geste("assis", "Rester assis", "Sitting idle", "assise", 4.0, posture="assis", boucle=True, respire=1.0, objet_=[pose(0), pose(4.0)], droite=d2, gauche=g2,
              tete=[(0, 0, 0, 0), (1.2, 28, -3, 0), (2.6, -24, -8, 0), (4.0, 0, 0, 0)], buste=[(0, 0, 0, 0), (1.6, 4, 5, 0), (3.0, 1, -4, 0), (4.0, 0, 0, 0)]),
        geste("se_lever", "Se lever", "Stand up", "assise", 1.5, posture="assis", objet_=[pose(0), pose(1.5)], droite=d3, gauche=g3,
              postures=[(0, "assis"), (.55, "plie"), (1.5, "debout")], evenements=[ev(.5, "debout", son)]),
    ]


def chaise(r):
    g = siege(r, "assise", "bois_pose")
    d, gg = V(r, "main_droite"), V(r, "main_gauche")
    mil = [(a + b) / 2 for a, b in zip(d, gg)]
    porte = lambda t, dz=0.0: objet(t, "ventre", (.17, 0, -.02 + dz), (0, 0, 0), mil)
    pose = lambda t: au_sol(t, r, .51)
    prend = lambda t: (sur(t, d, "poignee_verticale_d", "poing"), sur(t, gg, "poignee_verticale_g", "poing"))
    d1, g1 = mains((ballant_d(0), ballant_g(0)), prend(.7), prend(1.8))
    d2, g2 = mains(prend(0), prend(1.2))
    d3, g3 = mains(prend(0), prend(1.0), (ballant_d(1.7), ballant_g(1.7)))
    return g + [
        geste("prendre", "Soulever la chaise", "Pick up", "transport", 1.8, objet_=[pose(0), pose(.8), porte(1.8)], droite=d1, gauche=g1,
              postures=[(0, "debout"), (.65, "incline_bas"), (.9, "incline_bas"), (1.8, "debout")], tete=[(0, 0, 0, 0), (.6, 0, -18, 0), (1.8, 0, 0, 0)],
              evenements=[ev(.8, "chaise_saisie", "bois_pose")]),
        geste("porter", "Porter la chaise", "Carry", "transport", 1.2, boucle=True, haut_du_corps=True, respire=.6,
              objet_=[porte(0), porte(.3, -.012), porte(.6), porte(.9, -.012), porte(1.2)], droite=d2, gauche=g2),
        geste("poser", "Poser la chaise", "Put down", "transport", 1.7, objet_=[porte(0), pose(1.0), pose(1.7)], droite=d3, gauche=g3,
              postures=[(0, "debout"), (.9, "incline_bas"), (1.1, "incline_bas"), (1.7, "debout")], tete=[(0, 0, 0, 0), (.8, 0, -18, 0), (1.7, 0, 0, 0)],
              evenements=[ev(1.0, "chaise_posee", "bois_pose")]),
    ]


def banc(r):
    return siege(r, "assise_2", "bois_craque")


def table(r):
    x_bord = .10
    pose = lambda t: au_sol(t, r, x_bord + .40)
    dy = abs(V(r, "main_droite")[1])
    haut = V(r, "milieu")[2]
    bx = -.40 + .07                                                  # à 9 cm du bord proche
    pd, pg = [bx, -dy, haut], [bx, dy, haut]
    appui = lambda t: (sur(t, pd, "a_plat_d", "plate"), sur(t, pg, "a_plat_g", "plate"))
    d1, g1 = mains((ballant_d(0), ballant_g(0)), appui(.7), appui(2.0), (ballant_d(2.6), ballant_g(2.6)))
    cercle = [(0, 0, 0), (.08, -.06, 0), (.13, .03, 0), (.06, .11, 0), (0, 0, 0)]
    frotte = [sur(i * .5, plus([bx + .04, -dy, haut + .012], c), "a_plat_d", "plate") for i, c in enumerate(cercle)]
    assis = lambda t: au_sol(t, r, .03 + .40)
    accoude = lambda t: (sur(t, [-.33, -.19, haut], "a_plat_d", "repos"), sur(t, [-.33, .19, haut], "a_plat_g", "repos"))
    d3, g3 = mains(accoude(0), accoude(4.0))
    pianote = lambda t, x, y, z: sur(t, [x, y, haut + z], "a_plat_d", "repos")
    d3 = [d3[0], pianote(1.0, -.33, -.19, 0), pianote(1.5, -.29, -.16, .05), pianote(2.0, -.32, -.19, 0), d3[1]]
    return [
        geste("s_appuyer", "S'appuyer sur la table", "Lean on table", "usage", 2.6, objet_=[pose(0), pose(2.6)], droite=d1, gauche=g1,
              postures=[(0, "debout"), (.7, "incline"), (2.0, "incline"), (2.6, "debout")], tete=[(0, 0, 0, 0), (1.0, 0, 8, 0), (2.6, 0, 0, 0)],
              evenements=[ev(.7, "mains_posees", "bois_pose")]),
        geste("essuyer", "Essuyer la table", "Wipe table", "usage", 2.0, posture="incline", boucle=True, objet_=[pose(0), pose(2.0)], droite=frotte,
              gauche=[sur(0, pg, "a_plat_g", "plate"), sur(2.0, pg, "a_plat_g", "plate")], tete=[(0, -6, -16, 0), (1.0, 6, -16, 0), (2.0, -6, -16, 0)],
              buste=[(0, 13, -8, 0), (1.0, 19, 8, 0), (2.0, 13, -8, 0)], evenements=[ev(0, "frotte", "chiffon")]),
        geste("assis_a_table", "Assis à table", "Sitting at table", "assise", 4.0, posture="assis", boucle=True, respire=1.0, objet_=[assis(0), assis(4.0)],
              droite=d3, gauche=g3, buste=[(0, 6, 0, 0), (2.0, 10, 0, 0), (4.0, 6, 0, 0)], tete=[(0, 0, -12, 0), (1.5, 10, -6, 0), (3.0, -8, -14, 0), (4.0, 0, -12, 0)]),
    ]


# ------------------------------------------------------------------ objets portés à une main
def une_main(r, portee, pliee=None, releve=None, ecart=-.24):
    """Prendre au sol, porter à côté, poser : `portee` = place de la poignée par rapport au bassin."""
    p = V(r, "main_droite")
    anse = next((o["nom"] for o in r["os"] if o["nom"] == "anse"), None)
    cible = anse if (anse and releve) else p
    prise = "manche"
    cote = lambda t, dz=0.0, dx=0.0: objet(t, "bassin", plus(portee, (dx, 0, dz)), (0, 0, 0), p)
    pose = lambda t: au_sol(t, r, .31, ecart)
    genou = lambda t: corps(t, "bassin", (.27, .17, .03), (.45, -.3, -.85), (1, .1, .3), "repos")
    tient = lambda t, **kw: sur(t, cible, prise, "poing", **kw)
    baisse = lambda a, b, c, d: [(a, "debout"), (b, "ramasse"), (c, "ramasse"), (d, "debout")]
    out = [
        geste("prendre", "Prendre", "Pick up", "transport", 1.6, objet_=[pose(0), pose(.75), cote(1.6)],
              droite=[ballant_d(0), tient(.7, **({"suit": releve} if releve and anse else {})), tient(1.6, **({"suit": releve} if releve and anse else {}))],
              gauche=[ballant_g(0), genou(.7), genou(.9), ballant_g(1.6)], postures=baisse(0, .65, .85, 1.6), tete=[(0, 0, 0, 0), (.6, -12, -25, 0), (1.6, 0, 0, 0)],
              animation_objet=(releve, .72) if releve else None, evenements=[ev(.72, "saisi", r["_son"])]),
        geste("porter", "Porter", "Carry", "transport", 1.2, boucle=True, haut_du_corps=True, respire=.5,
              objet_=[cote(0), cote(.3, -.015, .012), cote(.6), cote(.9, -.015, -.012), cote(1.2)],
              droite=[sur(0, p, prise, "poing"), sur(1.2, p, prise, "poing")], gauche=[ballant_g(0), ballant_g(1.2)]),
        geste("poser", "Poser", "Put down", "transport", 1.7, objet_=[cote(0), pose(.9), pose(1.7)],
              droite=[sur(0, p, prise, "poing"), sur(.95, p, prise, "poing"), sur(1.05, p, prise, "ouverte"), ballant_d(1.6)],
              gauche=[ballant_g(0), genou(.9), genou(1.1), ballant_g(1.7)], postures=baisse(0, .85, 1.1, 1.7), tete=[(0, 0, 0, 0), (.8, -12, -25, 0), (1.7, 0, 0, 0)],
              animation_objet=(pliee, 1.08) if pliee else None, evenements=[ev(.9, "pose_au_sol", r["_son"])]),
    ]
    return out


def seau(r):
    r["_son"] = "seau_pose"
    p, g_ = V(r, "main_droite"), V(r, "main_gauche")
    verse = lambda t, a, x=.47, z=.76: objet(t, "monde", (x, -.07, z), (90, 0, a), p)          # +a : la bouche part vers l'avant
    tient = lambda t, a=0: sur(t, p, anse_(a), "poing")
    dessous = lambda t: sur(t, [.0, .09, g_[2] - .005], "sous_g90", "boule")
    porte = lambda t: objet(t, "bassin", (.03, -.27, -.075), (0, 0, 0), p)
    passe = lambda t: objet(t, "bassin", (.24, -.30, -.04), (45, 0, 0), p)          # le seau s'écarte de la cuisse avant de venir devant
    # posé à 27 cm sur la droite (24 pour les autres) : en le prenant, la main ne traverse plus le tibia
    return une_main(r, (.03, -.27, -.075), pliee="rabattre_anse", releve="relever_anse", ecart=-.27) + [
        geste("verser", "Verser le seau", "Pour", "usage", 3.4,
              objet_=[porte(0), passe(.45), verse(1.0, 0), verse(1.7, 46, .53, .88), verse(2.3, 62, .55, .90), verse(2.9, 0), porte(3.4)],
              droite=[tient(0), tient(1.0, 22), tient(1.7, 68), tient(2.3, 80), tient(2.9, 22), tient(3.4)],
              gauche=[ballant_g(0), ballant_g(.9), dessous(1.65), dessous(2.35), ballant_g(3.0), ballant_g(3.4)],
              postures=[(0, "debout"), (.9, "verse"), (2.6, "verse"), (3.4, "debout")], tete=[(0, 0, 0, 0), (1.0, 0, -14, 0), (2.7, 0, -14, 0), (3.4, 0, 0, 0)],
              evenements=[ev(1.55, "eau_coule", "eau_versee")]),
    ]


def lanterne(r):
    r["_son"] = "lanterne_posee"
    p, mol, fond = V(r, "main_droite"), V(r, "molette"), V(r, "fond")
    haut = lambda t, dz=0.0: objet(t, "epaule_d", (.34, -.13, .08 + dz), (90, 0, 0), p)
    cote = lambda t: objet(t, "bassin", (.05, -.26, -.075), (0, 0, 0), p)
    tient = lambda t: sur(t, p, "manche", "poing")
    leve = lambda t: dict(sur(t, p, "anse_haute", "poing"), coude=[.15, -.45, -1.0])
    pose = lambda t: au_sol(t, r, .24, .03)
    ferme = lambda t: sur(t, plus(fond, (0, .095, .045)), "a_plat_g", "boule")
    vis = lambda t: sur(t, "molette", "bouton", "pince", suit="allumer")
    return une_main(r, (.05, -.26, -.075)) + [
        geste("eclairer", "Lever la lanterne pour éclairer", "Hold high", "usage", 2.4, boucle=True, haut_du_corps=True, respire=1.0,
              objet_=[haut(0), haut(1.2, .02), haut(2.4)], droite=[leve(0), leve(2.4)], gauche=[ballant_g(0), ballant_g(2.4)],
              tete=[(0, -8, 4, 0), (1.2, 16, 2, 0), (2.4, -8, 4, 0)]),
        geste("lever_la_lanterne", "Lever la lanterne", "Raise", "usage", 1.0, haut_du_corps=True, objet_=[cote(0), objet(.5, "bassin", (.27, -.28, .13), (45, 0, 0), p), haut(1.0)],
              droite=[tient(0), tient(.45), leve(1.0)], gauche=[ballant_g(0), ballant_g(1.0)]),
        geste("allumer", "Allumer la lanterne", "Light", "usage", 3.0, posture="a_genou_bas", objet_=[pose(0), pose(3.0)], animation_objet=("allumer", .4),
              droite=[corps(0, "ventre", (.14, -.16, -.05), (1, 0, -.3), (0, 1, 0), "repos"), vis(.6), vis(2.4), corps(3.0, "ventre", (.14, -.16, -.05), (1, 0, -.3), (0, 1, 0), "repos")],
              gauche=[ballant_g(0), ferme(.6), ferme(2.5), ballant_g(3.0)], tete=[(0, -6, -28, 0), (3.0, -6, -28, 0)],
              buste=[(0, 4, 0, 0), (.6, 50, -20, 0), (2.5, 50, -20, 0), (3.0, 4, 0, 0)],
              evenements=[ev(1.0, "allumette", "allumette"), ev(1.6, "flamme", "globe_verre")]),
    ]


def nasse(r):
    r["_son"] = "grillage_tinte"
    p, bout = V(r, "main_droite"), V(r, "main_gauche")
    g = une_main(r, (.03, -.33, -.05), ecart=-.34)
    for x in g:
        if x["id"] == "poser":
            x["id"], x["nom"] = "poser_a_l_eau", {"fr": "Poser la nasse (à l'eau)", "en": "Set the trap"}
            x["evenements"] = [ev(.9, "a_l_eau", "eau_plouf")]
        if x["id"] == "prendre":
            x["id"], x["nom"] = "relever", {"fr": "Relever la nasse", "en": "Lift the trap"}
            x["evenements"] = [ev(.72, "saisie", "eau_ruisselle")]
    devant = lambda t, a, dz=0.0: objet(t, "monde", (.44, -.09, .86 + dz), (90, 0, -a), p)
    biais = lambda t: objet(t, "bassin", (.24, -.34, .0), (45, 0, 8), p)
    cote = lambda t: objet(t, "bassin", (.03, -.33, -.05), (0, 0, 0), p)
    tient = lambda t, a=0: sur(t, p, anse_(a), "poing")
    soutient = lambda t: sur(t, [-bout[0] * 0.45, bout[1], bout[2]], "bout_g", "boule")
    return g + [
        geste("vider", "Ouvrir la trappe et vider", "Empty", "usage", 3.6, objet_=[cote(0), biais(.45), devant(1.0, 0), devant(1.5, -26), devant(1.9, -36, .03), devant(2.1, -28), devant(2.3, -38, .02), devant(2.6, -26), biais(3.1), cote(3.6)],
              animation_objet=("ouvrir_trappe", 1.0), droite=[tient(0), tient(1.0, 22), tient(1.5, 48), tient(1.9, 60), tient(2.1, 48), tient(2.3, 60), tient(2.6, 48), tient(3.6)],
              gauche=[ballant_g(0), soutient(1.2), soutient(2.6), ballant_g(3.4)], tete=[(0, 0, 0, 0), (1.3, 0, -16, 0), (2.6, 0, -16, 0), (3.6, 0, 0, 0)],
              postures=[(0, "debout"), (.95, "verse"), (2.7, "verse"), (3.6, "debout")],
              evenements=[ev(1.1, "trappe_ouverte", "grillage_tinte"), ev(1.9, "vide", "eau_ruisselle")]),
    ]


# ------------------------------------------------------------------ caisse et tonneau
def caisse(r):
    d, gg, mor = V(r, "main_droite"), V(r, "main_gauche"), V(r, "moraillon")
    mil = [(a + b) / 2 for a, b in zip(d, gg)]
    porte = lambda t, dz=0.0: objet(t, "bassin", (.285, 0, .06 + dz), (0, 0, 0), mil)
    pose = lambda t: au_sol(t, r, .44)
    passe = lambda t: objet(t, "bassin", (.40, 0, -.04), (0, 0, 0), mil)          # entre le sol et le portage : devant les cuisses
    prend = lambda t: (sur(t, d, "corde_d", "poing"), sur(t, gg, "corde_g", "poing"))
    d1, g1 = mains((ballant_d(0), ballant_g(0)), prend(.8), prend(2.0))
    d2, g2 = mains(prend(0), prend(1.2))
    d3, g3 = mains(prend(0), prend(1.2), (ballant_d(2.0), ballant_g(2.0)))
    bas = lambda a, b, c, e: [(a, "debout"), (b, "souleve"), (c, "souleve"), (e, "debout")]
    loin = lambda t: au_sol(t, r, .41)
    leve = lambda t, son: sur(t, "moraillon", "bouton", "pince", suit=son)
    return [
        geste("soulever", "Soulever la caisse", "Lift", "transport", 2.0, objet_=[pose(0), pose(.9), passe(1.45), porte(2.0)], droite=d1, gauche=g1, postures=bas(0, .75, 1.0, 2.0),
              tete=[(0, 0, 0, 0), (.7, 0, -20, 0), (2.0, 0, 0, 0)], evenements=[ev(.9, "saisie", "caisse_posee")]),
        geste("porter", "Porter la caisse", "Carry", "transport", 1.2, boucle=True, haut_du_corps=True, respire=.6,
              objet_=[porte(0), porte(.3, -.012), porte(.6), porte(.9, -.012), porte(1.2)], droite=d2, gauche=g2, buste=[(0, -2, 0, 0), (1.2, -2, 0, 0)]),
        geste("poser", "Poser la caisse", "Put down", "transport", 2.0, objet_=[porte(0), passe(.6), pose(1.2), pose(2.0)], droite=d3, gauche=g3, postures=bas(0, 1.1, 1.3, 2.0),
              tete=[(0, 0, 0, 0), (1.0, 0, -20, 0), (2.0, 0, 0, 0)], evenements=[ev(1.2, "posee", "caisse_posee")]),
        geste("ouvrir", "Ouvrir le couvercle", "Open lid", "usage", 2.6, objet_=[au_sol(0, r, .42), au_sol(2.6, r, .42)], animation_objet=("ouvrir_couvercle", .7),
              droite=[ballant_d(0), leve(.7, "ouvrir_couvercle"), leve(1.25, "ouvrir_couvercle"), ballant_d(2.2)], gauche=[ballant_g(0), ballant_g(2.6)],
              buste=[(0, 0, 0, 0), (.7, 28, 0, 0), (1.3, 24, 0, 0), (2.6, 0, 0, 0)],
              postures=[(0, "debout"), (.65, "plie"), (1.9, "plie"), (2.6, "debout")], tete=[(0, 0, 0, 0), (.6, 0, -26, 0), (2.0, 0, -20, 0), (2.6, 0, 0, 0)],
              evenements=[ev(.9, "couvercle_ouvert", "couvercle_grince")]),
        geste("fermer", "Refermer le couvercle", "Close lid", "usage", 2.2, objet_=[loin(0), loin(2.2)], animation_objet=("fermer_couvercle", .7),
              droite=[ballant_d(0), leve(.65, "fermer_couvercle"), leve(1.15, "fermer_couvercle"), ballant_d(1.9)], gauche=[ballant_g(0), ballant_g(2.2)],
              buste=[(0, 0, 0, 0), (.65, 40, -12, 0), (1.15, 22, -5, 0), (2.2, 0, 0, 0)],
              postures=[(0, "debout"), (.65, "plie"), (1.7, "plie"), (2.2, "debout")], tete=[(0, 0, 0, 0), (.6, 0, -22, 0), (2.2, 0, 0, 0)],
              evenements=[ev(1.75, "couvercle_ferme", "couvercle_claque")]),
    ]


def tonneau(r):
    d, g_, centre = V(r, "main_droite"), V(r, "main_gauche"), V(r, "centre")
    bas = base(r)
    R = .31
    rb = R / 1.2
    x0 = .60

    def droit(t, angle, lacet=0.0):
        """Penché de `angle` vers le personnage, sur le bord de son fond."""
        return objet(t, "monde", (x0 - rb, 0, 0), (lacet, angle, 0), plus(bas, (-rb, 0, 0)))
    prend = lambda t: (sur(t, d, "a_plat_d", "boule"), sur(t, g_, "a_plat_g", "boule"))
    d1, g1 = mains((ballant_d(0), ballant_g(0)), prend(.6), prend(1.8))
    d2, g2 = mains(prend(0), prend(2.0))
    d3, g3 = mains(prend(0), prend(.9), (ballant_d(1.6), ballant_g(1.6)))
    def couche(t, avance, allure="doux"):
        """Couché, axe en travers, roulé de `avance` mètres."""
        return objet(t, "monde", (x0 + .03 + avance, 0, R), (0, -math.degrees(avance / R), 90), centre, allure)
    def pousse(t, theta, avance):
        """Les deux paumes posées sur le flanc du tonneau couché : `theta` = hauteur du contact autour de l'axe (0 : plein arrière, 90 : dessus),
        `avance` = chemin roulé à cet instant. La cible d'une main libre est son poignet : on recule de la paume (6,5 cm) et de son épaisseur."""
        c, s, rp = math.cos(math.radians(theta)), math.sin(math.radians(theta)), .30          # rayon du flanc à 20 cm du milieu
        x = x0 + .03 + avance - rp * c - .065 * s - .028 * c
        z = R + rp * s - .065 * c + .028 * s
        return (corps(t, "monde", (x, -.20, z), (s, 0, c), (0, 1, 0), "boule"), corps(t, "monde", (x, .20, z), (s, 0, c), (0, -1, 0), "boule"))
    d4, g4 = mains((ballant_d(0), ballant_g(0)), pousse(.65, 50, 0), pousse(1.0, 45, .13), pousse(1.35, 40, .26), (ballant_d(2.2), ballant_g(2.2)))
    return [
        geste("basculer", "Basculer le tonneau sur le chant", "Tilt", "usage", 1.8, objet_=[droit(0, 0), droit(.7, 0), droit(1.8, 14)], droite=d1, gauche=g1,
              postures=[(0, "debout"), (.6, "incline"), (1.8, "incline")], tete=[(0, 0, -15, 0), (1.8, 0, -15, 0)], evenements=[ev(.9, "bascule", "tonneau_bascule")]),
        geste("rouler_sur_le_chant", "Rouler sur le chant", "Roll on rim", "transport", 2.0, posture="incline", boucle=True,
              objet_=[droit(0, 14, -14), droit(.5, 12, 0), droit(1.0, 14, 14), droit(1.5, 12, 0), droit(2.0, 14, -14)], droite=d2, gauche=g2,
              buste=[(0, 0, -5, 0), (1.0, 0, 5, 0), (2.0, 0, -5, 0)], tete=[(0, 0, -15, 0)], evenements=[ev(0, "roule", "tonneau_roule")]),
        geste("redresser", "Redresser le tonneau", "Set upright", "usage", 1.6, objet_=[droit(0, 14), droit(.8, 0, 0), droit(1.6, 0)], droite=d3, gauche=g3,
              postures=[(0, "incline"), (.9, "incline"), (1.6, "debout")], tete=[(0, 0, -15, 0), (1.6, 0, 0, 0)], evenements=[ev(.8, "pose", "tonneau_pose")]),
        geste("pousser_couche", "Pousser le tonneau couché", "Push barrel", "usage", 2.2, objet_=[couche(0, 0), couche(.65, 0), couche(1.35, .26, "lin"), couche(2.2, .48, "sec")],
              droite=d4, gauche=g4, postures=[(0, "debout"), (.65, "plie"), (1.05, "pousse_bas"), (1.4, "pousse_bas"), (2.2, "debout")], tete=[(0, 0, -12, 0)],
              evenements=[ev(.7, "poussee", "tonneau_roule")]),
    ]


# ------------------------------------------------------------------ pirogue et pagaie
def pirogue(r):
    banc_, poupe = V(r, "banc_arriere"), V(r, "poupe")
    pd, pg = V(r, "main_droite"), V(r, "main_gauche")
    pose = lambda t: objet(t, "monde", (-.07, 0, banc_[2] - base(r)[2]), (0, 0, 0), banc_)
    tient = lambda t: (sur(t, [banc_[0] + .22, banc_[1] - .37, banc_[2] + .24], "a_plat_d", "poignee"), sur(t, [banc_[0] + .22, banc_[1] + .37, banc_[2] + .24], "a_plat_g", "poignee"))
    d1, g1 = mains((ballant_d(0), ballant_g(0)), tient(.9), tient(1.5), cuisses(2.2, .32, .28))
    d2, g2 = mains(cuisses(0, .32, .28), tient(.55), tient(1.0), (ballant_d(1.9), ballant_g(1.9)))
    zp = poupe[2] - base(r)[2]
    pousse = lambda t, x, allure="doux": objet(t, "monde", (x, 0, zp), (0, 0, 0), poupe, allure)
    mp = lambda t: (sur(t, pd, "a_plat_d", "plate"), sur(t, pg, "a_plat_g", "plate"))
    d3, g3 = mains((ballant_d(0), ballant_g(0)), mp(.7), mp(1.25), (ballant_d(2.0), ballant_g(2.0)))
    return [
        geste("s_asseoir", "S'asseoir dans la pirogue", "Sit in pirogue", "bateau", 2.2, objet_=[pose(0), pose(2.2)], droite=d1, gauche=g1,
              postures=[(0, "debout"), (.9, "descend_barque"), (1.6, "assis_bas"), (2.2, "assis_bas")], tete=[(0, 0, 0, 0), (.7, 0, -24, 0), (2.2, 0, 0, 0)],
              evenements=[ev(1.5, "assis", "coque_cogne")]),
        geste("se_lever", "Se lever dans la pirogue", "Stand in pirogue", "bateau", 1.9, posture="assis_bas", objet_=[pose(0), pose(1.9)], droite=d2, gauche=g2,
              postures=[(0, "assis_bas"), (.8, "descend_barque"), (1.9, "debout")], evenements=[ev(.9, "clapot", "eau_clapot")]),
        geste("pousser_du_bord", "Pousser la pirogue à l'eau", "Push off", "bateau", 2.4,
              objet_=[pousse(0, .42), pousse(.75, .42), pousse(1.25, .56, "lin"), pousse(2.4, .95, "sec")], droite=d3, gauche=g3,
              postures=[(0, "debout"), (.7, "ramasse"), (1.25, "pousse_bas"), (2.4, "debout")], tete=[(0, 0, -10, 0)],
              evenements=[ev(.9, "glisse", "coque_glisse"), ev(1.7, "a_flot", "eau_clapot")]),
    ]


def pagaie(r):
    bas_, haut = V(r, "main_droite"), V(r, "main_gauche")

    def P(t, x, y, z, tang, roul, allure="doux"):
        return objet(t, "monde", (x, y, z), (0, tang, roul), bas_, allure)

    def coup(s):
        """s = -1 : à tribord (droite) ; +1 : à bâbord. Prise d'eau devant, tirage, sortie derrière, retour au-dessus de l'eau."""
        return [P(0, .43, .38 * s, .45, 23, 25 * s), P(.55, .29, .38 * s, .42, 5, 26 * s, "lin"), P(1.1, .12, .40 * s, .45, -16, 26 * s, "lin"),
                P(1.4, .18, .47 * s, .50, -5, 34 * s), P(1.8, .43, .38 * s, .45, 23, 25 * s)]
    md = [sur(0, bas_, "poignee_verticale_d", "poing"), sur(1.8, bas_, "poignee_verticale_d", "poing")]
    mg = [sur(0, haut, "pommeau_g", "poignee"), sur(1.8, haut, "pommeau_g", "poignee")]
    buste = lambda s: [(0, 10, 16 * s, 0), (1.1, -2, -10 * s, 0), (1.45, 2, 0, 0), (1.8, 10, 16 * s, 0)]
    travers = lambda t: objet(t, "bassin", (.40, 0, .18), (0, 0, 90), [0, 0, .25])
    return [
        geste("pagayer_droite", "Pagayer à droite", "Paddle right", "bateau", 1.8, posture="assis_bas", boucle=True, haut_du_corps=True,
              objet_=coup(-1), droite=md, gauche=mg, buste=buste(1), tete=[(0, 0, -4, 0)], evenements=[ev(.05, "pelle_a_l_eau", "pagaie_plouf"), ev(1.15, "pelle_sortie", "pagaie_egoutte")]),
        geste("pagayer_gauche", "Pagayer à gauche", "Paddle left", "bateau", 1.8, posture="assis_bas", boucle=True, haut_du_corps=True,
              objet_=coup(1), droite=[sur(0, haut, "pommeau_d", "poignee"), sur(1.8, haut, "pommeau_d", "poignee")],
              gauche=[sur(0, bas_, "poignee_verticale_g", "poing"), sur(1.8, bas_, "poignee_verticale_g", "poing")], buste=buste(-1), tete=[(0, 0, -4, 0)],
              evenements=[ev(.05, "pelle_a_l_eau", "pagaie_plouf"), ev(1.15, "pelle_sortie", "pagaie_egoutte")]),
        geste("tenir_en_travers", "Tenir la pagaie en travers des genoux", "Rest paddle", "bateau", 3.0, posture="assis_bas", boucle=True, haut_du_corps=True, respire=1.0,
              objet_=[travers(0), travers(3.0)], droite=[sur(0, [0, 0, .44], "a_plat_d", "poignee"), sur(3.0, [0, 0, .44], "a_plat_d", "poignee")],
              gauche=[sur(0, [0, 0, .08], "a_plat_g", "poignee"), sur(3.0, [0, 0, .08], "a_plat_g", "poignee")], tete=[(0, -8, 0, 0), (1.5, 10, 0, 0), (3.0, -8, 0, 0)]),
    ]


# ------------------------------------------------------------------ porte
def porte(r):
    pose = lambda t: objet(t, "monde", (.38, -.10, 0), (0, 0, 0), base(r))
    face = base(r)[0] - .02                                          # parement du vantail côté personnage
    pg = lambda t, a: sur(t, "poignee", "poignee_verticale_d", "poignee", suit=a)
    loq = lambda t: sur(t, "bout_loquet", "bouton", "plate", suit="ouvrir")
    toc = lambda t, x, allure="doux": sur(t, [face + x + .065, -.04, 1.40 + base(r)[2]], "poignee_verticale_d", "poing", allure=allure)
    return [
        geste("ouvrir", "Ouvrir la porte", "Open door", "porte", 2.6, objet_=[pose(0), pose(2.6)], animation_objet=("ouvrir", .55),
              droite=[ballant_d(0), loq(.55), loq(.82), pg(.98, "ouvrir"), pg(1.2, "ouvrir"), ballant_d(1.9)], gauche=[ballant_g(0), ballant_g(2.6)],
              postures=[(0, "debout"), (.6, "debout"), (1.2, "tend_le_bras"), (2.0, "pas_avant"), (2.6, "debout")], tete=[(0, 0, 0, 0), (.5, -10, -12, 0), (1.5, 0, 0, 0)],
              evenements=[ev(.75, "loquet_leve", "loquet_bois"), ev(1.0, "porte_grince", "porte_grince")]),
        geste("fermer", "Tirer la porte entrebâillée", "Pull door shut", "porte", 2.2, objet_=[pose(0), pose(2.2)], animation_objet=("fermer_entrebaillee", .7),
              droite=[ballant_d(0), pg(.65, "fermer_entrebaillee"), pg(1.65, "fermer_entrebaillee"), ballant_d(2.2)], gauche=[ballant_g(0), ballant_g(2.2)],
              postures=[(0, "debout"), (.65, "tend_le_bras"), (1.6, "debout"), (2.2, "debout")], tete=[(0, 0, -6, 0)], buste=[(0, 0, 0, 0), (.65, 8, -16, 0), (1.6, 0, 0, 0)],
              evenements=[ev(1.6, "porte_fermee", "porte_claque")]),
        geste("frapper", "Frapper à la porte", "Knock", "porte", 2.0, objet_=[pose(0), pose(2.0)],
              droite=[ballant_d(0), toc(.55, -.09), toc(.7, 0, "chute"), toc(.85, -.08), toc(1.0, 0, "chute"), toc(1.15, -.08), toc(1.3, 0, "chute"), toc(1.45, -.09), ballant_d(2.0)],
              gauche=[ballant_g(0), ballant_g(2.0)], evenements=[ev(.7, "toc", "toc_toc"), ev(1.0, "toc", "toc_toc"), ev(1.3, "toc", "toc_toc")]),
    ]


CATALOGUE = dict(chaise=chaise, banc=banc, table=table, seau=seau, caisse=caisse, tonneau=tonneau, lanterne=lanterne, nasse=nasse,
                 pirogue=pirogue, pagaie=pagaie, porte=porte)
# décor ajouté aux images de contrôle (pas au jeu) : (geste) -> [(objet, point, position devant le personnage)]
DECORS = {("secteur_table", "assis_a_table"): [("secteur_chaise", "assise", (-.27, 0, .47))]}
for _g in ("pagayer_droite", "pagayer_gauche", "tenir_en_travers"):
    DECORS[("secteur_pagaie", _g)] = [("secteur_pirogue", "banc_arriere", (-.07, 0, .2))]


def catalogue(secteur):
    out = {}
    for ident, r in secteur.items():
        out[ident] = CATALOGUE[r["objet"]](dict(r))
    return out


def lit():
    with open(os.path.join(DATA, "secteur_bayou.json"), encoding="utf-8") as f:
        return json.load(f)["objets"]


def lit_json(chemin, defaut):
    if not os.path.exists(chemin):
        return defaut
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def inscrit_interactions(secteur, gestes_):
    """Entrées des objets du secteur d'essai dans data/modeles/interactions.json (prises, parties, animations, gestes, état de vérification)."""
    ref = lit_json(os.path.join(DATA, "interactions.json"), {"objets": {}})
    suivi = lit_json(os.path.join(DATA, "passes", "secteur.json"), {})
    etat = lambda p: "verifiee_dans_blender" if p >= 4 else "a_verifier"
    for ident, r in secteur.items():
        s = suivi.get(ident, {})
        pa, pg = s.get("passes_animations_objet", 0), s.get("passes_gestes", 0)
        ref["objets"][ident] = dict(
            famille=r["objet"], fiche=r["fiche"], source="secteur_bayou.json", pret_dans=r["dossier"], glb=r["glb"], fbx=r["fbx"], textures=r["textures"],
            categorie=r["categorie"], portable=r["categorie"] == "objet_porte", dimensions_m=r["dimensions_m"], triangles=r["triangles"],
            repere=r["repere"], origine=r["origine"], origine_glb_dans_sm_m=r["origine_glb_dans_sm_m"], tenue=r["tenue"], os=r["os"],
            passes_modele=s.get("passes_modele", 0),
            animations={k: dict(v, etat=etat(pa), passes=pa) for k, v in r["animations"].items()},
            gestes=[dict(id=g["id"], nom=g["nom"], duree_s=g["duree_s"], boucle=g["boucle"], fbx=f"out/modeles/gestes/unreal/{ident}/{g['id']}.fbx", etat=etat(pg), passes=pg)
                    for g in gestes_.get(ident, [])],
            animation_personnage=("vérifiée dans Blender, import Unreal non essayé" if pg >= 4 else "à vérifier"), sons=r["sons"],
            os_objet="l'os « objet » du geste donne la position et l'orientation du GLB de l'objet, sans décalage", unreal="non essayé")
    ref["objets"] = dict(sorted(ref["objets"].items()))
    with open(os.path.join(DATA, "interactions.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(ref, f, ensure_ascii=False, indent=1)


def main():
    secteur = lit()
    out = catalogue(secteur)
    with open(os.path.join(DATA, "gestes_secteur.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(dict(note="Écrit par blender/objets_gestes.py. Ne pas corriger à la main. Format : docs/GESTES.md.", objets=out), f, ensure_ascii=False, separators=(",", ":"))
    inscrit_interactions(secteur, out)
    print(f"{sum(len(v) for v in out.values())} gestes pour {len(out)} objets")


if __name__ == "__main__":
    main()
