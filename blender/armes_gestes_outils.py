"""Gestes des outils : pelle, pioche, faux et rame (à deux mains, avec leur travail), fouet et chaîne (souples, voir `souple.py`).

Les trajectoires placent souvent le bout qui travaille (fer, pointe, lame, pale) par rapport au monde : ancre `monde`, `point` = ce bout.
"""
import math

from gestes import ballant_d, ballant_g, corps, geste, objet, sur

DEUX_MAINS = ("pelle", "pioche", "faux", "rame")
SOUPLES = ("fouet", "chaine")
OUTILS = DEUX_MAINS + SOUPLES

# porté dans le dos : (place par rapport au dos, rotation)
# en bandoulière : en biais dans le dos, de la hanche droite par-dessus l'épaule gauche (la lame de la faux vers l'arrière)
DOS = {"pelle": ((-.07, -.16, -.40), (0, 68, 90)), "pioche": ((-.08, -.14, -.36), (0, 68, 90)),
       "faux": ((-.10, -.20, -.20), (90, 66, 90)), "rame": ((-.07, -.16, -.26), (0, 68, 90))}

SOUPLE = {"fouet": {"os": [f"laniere_{i}" for i in range(1, 13)], "bout": "bouche", "raideur": .5, "pli": [16, 80], "masses": [1.0, .06],
                    "rayon": .011, "amorti": .9975, "lover": "lover"},
          "chaine": {"os": [f"maillon_{i}" for i in range(3, 9)], "bout": "bouche", "raideur": .05, "pli": [70, 95], "masses": [1.0, 1.0],
                     "bout_masse": 2.4, "rayon": .016, "amorti": .995}}


def _o(t, ancre, pos=(0, 0, 0), rot=(0, 0, 0), point=None, allure="doux"):
    """`gestes.objet`, les rotations écrites ici en (roulis, tangage, lacet) : l'ordre dans lequel on les règle."""
    return objet(t, ancre, pos, tuple(reversed(rot)), point, allure)


def son(fiche, role):
    s = fiche["sons"].get(role)
    return s["id"] if s else None


def poses(fiche):
    """Poses de transport et de maniement, au format des poses par famille d'`armes_gestes`."""
    return {k: (v[0], v[1], tuple(reversed(v[2]))) for k, v in _poses(fiche).items()}


def _poses(fiche):
    ident = fiche["id"]
    if ident in SOUPLES:
        garde = ("epaule_d", (.04, -.14, -.02), (0, 140, -10)) if ident == "fouet" else ("epaule_d", (.12, -.14, .04), (0, 125, -8))
        return {"vise": garde, "hanche": garde, "bas": ("cuisse_d", (.08, -.09, .05), (0, -38, -4)), "porte": ("hanche_d", (.14, -.08, .02), (0, -30, -6)),
                "manie": ("poitrine", (.30, -.10, -.14), (30, 10, 30)), "range": ("hanche_d", (.02, -.06, -.02), (0, -80, 0)),
                "epaule": ("epaule_d", (.14, -.08, -.02), (0, 150, 0))}
    dos = DOS[ident]
    garde = ("hanche_d", (.14, -.04, .08), (0, 28, 34))
    levee = 90 if ident == "faux" else 0                     # levé à droite de la tête, avant de passer dans le dos
    return {"vise": garde, "hanche": garde, "bas": ("hanche_d", (.17, -.03, .04), (0, -22, 48)), "porte": ("epaule_d", (.24, -.02, -.20), (0, 24, 180)),
            "manie": ("ventre", (.17, -.14, .04), (0, 22, 52)), "range": ("dos", *dos),
            "epaule": ("epaule_d", (.12, -.24, -.16), (levee, 78, 90))}


# poignées de la faux (la droite, en bas du manche ; la gauche, en haut) et béquille de la rame
NIB_D, NIB_G, BEQUILLE = [.715, .070, .118], [.265, .070, .108], [-.066, 0, 0]


def _prises(ident):
    """(point, prise) de la main droite puis de la gauche, en combat et au travail."""
    if ident == "faux":
        return (NIB_D, "faux"), (NIB_G, "faux")
    if ident == "rame":
        return (BEQUILLE, "pommeau"), ("main_gauche", "rame_g")
    return ("prise", "manche"), ("main_gauche", "manche")


def _deux(cles, ident="pelle"):
    """Clés (t) des deux mains posées sur le manche."""
    d, g = _prises(ident)
    return ([sur(t, d[0], d[1], "poing") for t in cles], [sur(t, g[0], g[1], "poing") for t in cles])


def _au_monde(t, point, pos, rot, allure="doux"):
    return _o(t, "monde", pos, rot, list(point), allure)


def _travail(ident, fr, en, duree, objets, postures, evenements, buste=(), tete=(), boucle=True, outil="pelle", **kw):
    d, g = _deux((0, duree), outil)
    return geste(ident, fr, en, "travail", duree, boucle=boucle, objet_=objets, droite=d, gauche=g, postures=postures,
                 posture=postures[0][1] if postures else "debout", buste=buste, tete=tete, evenements=evenements, **kw)


# ---------- outils à deux mains ----------
def _repos(fiche):
    ident = fiche["id"]
    # debout à côté du pied droit, une main en haut : (bout au sol, sa place, rotation, point et prise de la main, coude)
    bout, pos, rot, point, prise, coude = {
        "pelle": ((1.07, 0, 0), (.16, -.30, .01), (90, -89, 0), "prise", "pommeau", [-.2, -.5, -1.0]),     # paume posée sur la poignée
        "pioche": ((.77, 0, 0), (.22, -.30, .05), (90, -89, 0), "prise", "pommeau", [-.2, -.5, -1.0]),
        "faux": ((-.06, 0, 0), (.20, -.30, .01), (0, 88, 180), [1.04, 0, .046], "manche", None),
        "rame": ((1.30, 0, 0), (.38, -.27, .01), (0, -84, 0), BEQUILLE, "pommeau", [-.2, -.5, -1.0]),
    }[ident]
    pose = _au_monde(0, bout, pos, rot)
    d = [sur(0, point, prise, "poing"), sur(4.0, point, prise, "poing")]
    if coude:
        for k in d:
            k["coude"] = coude
    return geste("repos", "Tenir au repos", "Idle", "transport", 4.0, boucle=True, respire=1.0, objet_=[pose, {**pose, "t": 4.0}], droite=d,
                 gauche=[ballant_g(0), ballant_g(4.0)])


def _porter(fiche, ident, fr, en, duree, buste=()):
    roule = 180 if fiche["id"] == "faux" else 90 if fiche["id"] == "pioche" else 0
    base = (roule, 24, 180)
    cle = lambda t, dz, inc: _o(t, "epaule_d", (.24, -.02, -.19 + dz), (roule, 24 + inc, 180))
    q = duree / 4
    return geste(ident, fr, en, "transport", duree, boucle=True, haut_du_corps=True, respire=.5,
                 objet_=[cle(0, 0, 0), cle(q, -.015, -2), cle(2 * q, 0, 0), cle(3 * q, -.015, -2), cle(duree, 0, 0)],
                 droite=[sur(0, "prise", "manche", "poing"), sur(duree, "prise", "manche", "poing")], gauche=[ballant_g(0), ballant_g(duree)], buste=list(buste))


def _combat(fiche):
    """Coups et parades à deux mains."""
    ident_ = fiche["id"]
    p = _poses(fiche)
    faux = ident_ == "faux"
    point = NIB_D if faux else None                        # faux : les places désignent la poignée basse, tenue par la droite
    garde = ("poitrine", (.34, -.24, -.12), (0, 32, -40)) if faux else p["vise"]
    lent = 1.45

    def pose(t, ou, allure="doux"):
        return _o(t, ou[0], ou[1], ou[2], point, allure)

    def frappe(ident, fr, en, cles, t_coup, buste):
        cles = [(c[0] * lent, *c[1:]) for c in cles]
        buste = [(b[0] * lent, *b[1:]) for b in buste]
        t_coup *= lent
        d_ = cles[-1][0] + .45
        dr, ga = _deux((0, d_), ident_ if faux else "pelle")
        elan, coup = ("en_garde" if ident == "coup_de_haut" else "outil_fauche_garde", "outil_fauche_garde") if faux else ("arme_d_elan", "fente")
        return geste(ident, fr, en, "corps_a_corps", d_, posture="en_garde", postures=[(0, "en_garde"), (cles[0][0], elan), (t_coup, coup), (d_, "en_garde")],
                     objet_=[pose(0, garde)] + [pose(c[0], c[1:4], c[4] if len(c) > 4 else "doux") for c in cles] + [pose(d_, garde)],
                     droite=dr, gauche=ga, buste=list(buste),
                     evenements=[(max(0, t_coup - .12), "elan", son(fiche, "coup_dans_le_vide")), (t_coup, "fenetre_d_impact", None)])

    tour = lambda a, b: [(0, 0, 0, 0), (.26, 0, a, 0), (.44, 8, b, 0), (1.0, 0, 0, 0)]
    dr, ga = _deux((0, 2.4), ident_ if faux else "pelle")
    out = [geste("garde", "En garde", "Guard", "combat", 2.4, posture="en_garde", boucle=True, respire=1.0, objet_=[pose(0, garde), pose(2.4, garde)], droite=dr, gauche=ga)]
    if faux:
        # de grands coups de faux, lame couchée : le haut du manche reste à côté du corps
        droite_ = [(.28, "monde", (.44, -.38, .76), (90, -30, -52)), (.44, "monde", (.56, -.20, .72), (90, -32, -4), "sec"), (.62, "monde", (.52, -.12, .86), (90, -30, 4)), (.84, "monde", (.40, -.38, .94), (90, -18, -18))]     # retour par la droite : le manche passe à côté du corps
        revers_ = [(.28, "monde", (.50, -.10, .80), (90, -30, 4)), (.44, "monde", (.62, -.22, .68), (90, -32, -8), "sec"), (.62, "monde", (.44, -.40, .76), (90, -30, -52))]
        # « de haut en bas » : un grand coup en biais, de l'épaule droite vers le sol à gauche (le bras gauche ne croise pas la poitrine)
        haut_ = [(.34, "monde", (.36, -.40, 1.16), (90, 8, -62)), (.52, "monde", (.54, -.12, .76), (90, -34, -4), "sec"), (.70, "monde", (.46, -.04, .70), (90, -38, 22)),
                 (.92, "monde", (.40, -.34, .94), (90, -18, -18))]
        bas_ = [(.28, "monde", (.48, -.36, .70), (90, -38, -46)), (.46, "monde", (.56, -.20, .62), (90, -42, 0), "sec"), (.62, "monde", (.46, -.12, .68), (90, -40, 4)), (.84, "monde", (.40, -.34, .92), (90, -22, -18))]
    else:
        droite_ = [(.28, "poitrine", (.06, -.14, -.16), (0, 24, -48)), (.44, "poitrine", (.22, -.08, -.18), (0, 2, 22), "sec"), (.62, "poitrine", (.14, .02, -.16), (0, 0, 76))]
        revers_ = [(.28, "poitrine", (.12, -.02, -.14), (0, 24, 80)), (.44, "poitrine", (.24, -.08, -.18), (0, 2, 8), "sec"), (.62, "poitrine", (.10, -.12, -.18), (0, -4, -42))]
        haut_ = [(.34, "tete", (.14, -.10, .02), (0, 112, 6)), (.52, "poitrine", (.20, -.08, -.26), (0, -18, 10), "sec"), (.70, "ventre", (.18, -.08, -.04), (0, -34, 12))]
        bas_ = [(.28, "hanche_d", (.04, -.06, .07), (0, -28, 10)), (.46, "poitrine", (.15, -.07, -.18), (0, 16, 30), "sec"), (.62, "poitrine", (.14, -.08, .06), (0, 66, 30))]
    out += [frappe("taille_droite", "Coup de droite à gauche", "Forehand swing", droite_, .44, tour(-28, 26)),
            frappe("revers", "Revers", "Backhand", revers_, .44, tour(22, -24)),
            frappe("coup_de_haut", "Coup de haut en bas", "Overhead", haut_, .52, [(0, 0, 0, 0), (.34, -10, -10, 0), (.55, 26, 8, 0), (1.0, 0, 0, 0)]),
            frappe("coup_de_bas", "Coup au ras du sol" if faux else "Coup remontant", "Low sweep" if faux else "Rising strike", bas_, .46, tour(-20, 16))]
    if not faux:
        out.append(frappe("estoc", "Coup de pointe", "Thrust", [(.24, "hanche_d", (-.04, -.07, .10), (0, 6, 22)), (.40, "ventre", (.28, -.10, .08), (0, 2, 14), "sec"), (.54, "ventre", (.20, -.10, .08), (0, 2, 16))], .40, [(0, 0, 0, 0), (.24, 0, -18, 0), (.40, 14, 16, 0), (.90, 0, 0, 0)]))
    parades = ((("monde", (.46, -.33, 1.55), (0, 6, -88)), ("monde", (.54, -.22, 1.18), (0, 30, -55))) if faux else
               (("tete", (.22, -.24, .28), (0, 6, 80)), ("poitrine", (.32, -.20, -.14), (0, 40, 70))))
    for (ident, fr, en, d_), ou in zip((("parer_haut", "Parer au-dessus de la tête", "High block", 1.35), ("parer_devant", "Parer devant soi", "Mid block", 1.2)), parades):
        dr, ga = _deux((0, d_), ident_ if faux else "pelle")
        out.append(geste(ident, fr, en, "corps_a_corps", d_, posture="en_garde", objet_=[pose(0, garde), pose(.42, ou), pose(d_ - .46, ou), pose(d_, garde)],
                         droite=dr, gauche=ga, evenements=[(.42, "parade_ouverte", None), (d_ - .4, "parade_fermee", None)]))
    return out


def _pelle(fiche):
    fer = (1.07, 0, 0)

    def cle(t, pos, rot, allure="doux"):
        return _au_monde(t, fer, pos, rot, allure)
    creuser = _travail("creuser", "Creuser et rejeter la terre", "Dig and throw", 3.4,
                       [cle(0, (.66, -.06, .14), (0, -56, 6)), cle(.45, (.68, -.06, -.06), (0, -60, 6), "sec"), cle(.75, (.68, -.06, -.10), (0, -62, 6)),
                        cle(1.15, (.66, .02, -.02), (0, -42, 6)), cle(1.65, (1.10, -.04, .62), (0, -6, 6)), cle(2.05, (.92, .46, 1.00), (70, 8, 40), "sec"),
                        cle(2.35, (.90, .48, .98), (80, 6, 42)), cle(3.4, (.66, -.06, .14), (0, -56, 6))],
                       [(0, "outil_penche"), (.45, "outil_bas"), (1.15, "outil_bas"), (1.75, "outil_penche"), (2.35, "outil_penche"), (3.4, "outil_penche")],
                       [(.45, "coup_de_pelle", son(fiche, "creuser")), (2.05, "terre_jetee", None)],
                       buste=[(0, 0, 0, 0), (1.15, 0, 0, 0), (2.05, -4, 30, 0), (2.4, -4, 30, 0), (3.4, 0, 0, 0)], tete=[(0, 0, -20, 0), (2.05, 20, -8, 0), (3.4, 0, -20, 0)])
    creuser["dans_le_sol"] = True                           # le fer entre dans la terre
    return [creuser]


def _pioche(fiche):
    def cle(t, pos, inc, allure="doux"):                    # la place de la main droite et l'inclinaison du manche
        return _o(t, "monde", pos, (0, inc, 4), None, allure)
    piocher = _travail("piocher", "Piocher", "Swing the pick", 2.4,
                       [cle(0, (.22, -.09, .94), -8), cle(.30, (.30, -.09, 1.22), 48), cle(.55, (.12, -.10, 1.60), 118), cle(.75, (.06, -.10, 1.64), 130),
                        cle(.96, (.32, -.09, 1.34), 56, "lineaire"), cle(1.14, (.27, -.09, .70), -38, "lineaire"), cle(1.36, (.27, -.09, .70), -38),
                        cle(1.65, (.26, -.09, .77), -20), cle(2.4, (.22, -.09, .94), -8)],
                       [(0, "outil_penche"), (.55, "arme_d_elan"), (.75, "arme_d_elan"), (1.14, "outil_bas"), (1.70, "outil_bas"), (2.4, "outil_penche")],
                       [(.90, "elan", son(fiche, "coup_dans_le_vide")), (1.14, "coup_de_pioche", son(fiche, "creuser"))],
                       buste=[(0, 0, 0, 0), (.65, -14, -6, 0), (1.05, 8, 4, 0), (2.4, 0, 0, 0)], tete=[(0, 0, -18, 0), (.6, 0, -4, 0), (1.05, 0, -22, 0), (2.4, 0, -18, 0)])
    return [piocher]


def _faux(fiche):
    def cle(t, pos, lacet, inc=-40, allure="doux"):         # la place de la main droite (poignée basse) ; lame couchée, qui pointe à gauche
        return _o(t, "monde", pos, (90, inc, lacet), NIB_D, allure)
    faucher = _travail("faucher", "Faucher", "Mow", 2.6,
                       [cle(0, (.52, -.32, .64), -40), cle(.35, (.49, -.31, .65), -45), cle(.75, (.62, -.28, .68), -26), cle(1.05, (.64, -.16, .68), 4),
                        cle(1.35, (.53, -.10, .67), 8), cle(1.75, (.50, -.18, .73), 0, -36), cle(2.6, (.52, -.32, .64), -40)],
                       [(0, "outil_fauche"), (2.6, "outil_fauche")],
                       [(.55, "coup_de_faux", son(fiche, "faucher"))], outil="faux",
                       buste=[(0, 6, -30, 0), (.35, 6, -36, 0), (1.35, 6, 32, 0), (1.75, 4, 22, 0), (2.6, 6, -30, 0)], tete=[(0, 0, -24, 0), (2.6, 0, -24, 0)])
    return [faucher]


def _rame(fiche):
    def cle(t, pos, inc, lacet, allure="doux"):             # la place du haut du manche (main droite), la pale vers le bas à gauche
        return _o(t, "monde", pos, (0, inc, lacet), None, allure)
    out = []
    for ident, fr, en, posture, dz in (("pagayer", "Pagayer debout", "Paddle standing", "outil_pagaie", 0.0),
                                       ("pagayer_genou", "Pagayer à genoux", "Paddle kneeling", "genou", -.38)):
        g = _travail(ident, fr, en, 2.4,
                     [cle(0, (.44, .06, 1.30 + dz), -54, 24), cle(.25, (.45, .08, 1.22 + dz), -62, 20, "sec"), cle(.95, (.40, .16, 1.19 + dz), -83, 8),
                      cle(1.30, (.34, .22, 1.15 + dz), -100, 2), cle(1.75, (.40, .14, 1.18 + dz), -55, 50), cle(2.4, (.44, .06, 1.30 + dz), -54, 24)],
                     [(0, posture), (2.4, posture)],
                     [(.25, "coup_de_rame", son(fiche, "pagayer"))], outil="rame",
                     buste=[(0, 16, -18, 0), (.95, 8, 4, 0), (1.30, 2, 16, 0), (1.75, 8, 0, 0), (2.4, 16, -18, 0)])
        for k in g["droite"]:
            k["coude"] = [.2, -.8, -.55]
        g["dans_le_sol"] = True                             # la pale passe sous les pieds : elle est dans l'eau
        out.append(g)
    return out


TRAVAIL = {"pelle": _pelle, "pioche": _pioche, "faux": _faux, "rame": _rame}


def _en_bandouliere(fiche, transports):
    """Sortir, ranger : le long manche monte debout à droite de la tête avant de passer dans le dos (il ne croise pas le visage)."""
    roulis = 90 if fiche["id"] == "faux" else 0
    for g in transports:
        if g["id"] in ("sortir", "ranger"):
            for k in g["objet"]:
                if k["ancre"] == "epaule_d":
                    vers_le_dos = k["pos"][0] < 0
                    k.update(pos=[-.01 if vers_le_dos else .10, -.29 if vers_le_dos else -.25, -.22], rot=[90, 76 if vers_le_dos else 70, roulis])
            # entre la garde et l'épaule, le manche passe loin devant : sinon il coupe le cou
            devant = {"t": .14 if g["id"] == "ranger" else .77, "ancre": "poitrine", "pos": [.24, -.22, -.06], "rot": [28, 40, roulis]}
            g["objet"] = sorted(g["objet"] + [devant], key=lambda k: k["t"])
            if g["id"] == "ranger":                   # la main revient par le côté, pas par le dos
                ecart = dict(g["droite"][-1], t=.74, pos=[.16, -.24, .20])
                g["droite"] = g["droite"][:-1] + [ecart, g["droite"][-1]]
    return transports


def _a_plat_ventre(transports):
    """Se coucher, se relever avec un long manche : la main gauche le lâche et va à terre (tenu à deux mains, le bras passerait dans le dos)."""
    terre = lambda t: corps(t, "monde", (.54, .30, .05), (1, -.2, -.25), (0, -1, 0), "ouverte")
    for g in transports:
        if g["id"] == "se_coucher":
            g["gauche"] = [g["gauche"][0], terre(.9)]
        elif g["id"] == "se_redresser":
            g["gauche"] = [terre(0), g["gauche"][-1]]
    return transports


def _posement(transports, lenteur):
    """Un long manche ne se dégaine pas en moins d'une seconde (les mains claquaient), et se pose un peu à l'écart des tibias."""
    for g in transports:
        if g["id"] in ("sortir", "ranger"):
            g["duree_s"] = round(g["duree_s"] * lenteur, 3)
            for piste in ("objet", "droite", "gauche"):
                g[piste] = [dict(k, t=round(k["t"] * lenteur, 3)) for k in g[piste]]
            for k in g["objet"]:
                if k.get("allure") == "rebond":       # l'élan d'arrivée d'une arme légère : un manche long claquait
                    del k["allure"]
            for piste in ("tete", "buste", "evenements"):
                if g.get(piste):
                    g[piste] = [(round(k[0] * lenteur, 3), *k[1:]) for k in g[piste]]
        if g["id"] in ("se_coucher", "se_redresser"):      # à plat ventre, le manche passe un peu à l'écart du buste
            for k in g["objet"]:
                if k["ancre"] == "hanche_d":
                    k["pos"] = [k["pos"][0] + .03, k["pos"][1] - .005, k["pos"][2]]
        if g["id"] in ("ramasser", "poser"):
            for k in g["objet"]:
                if k["ancre"] == "sol":
                    k["pos"] = [k["pos"][0] + .05, k["pos"][1] - .04, k["pos"][2]]
    return transports


def deux_mains(fiche, transports):
    """Pelle, pioche, faux, rame : transport (revu), coups à deux mains, travail de l'outil."""
    remplace = {"repos": _repos(fiche), "porter": _porter(fiche, "porter", "Porter sur l'épaule en marchant", "Carry on the shoulder", 1.2),
                "courir": _porter(fiche, "courir", "Porter en courant", "Sprint carry", .7, [(0, 14, -8, 0), (.35, 14, 8, 0), (.7, 14, -8, 0)])}
    transports = _posement(_a_plat_ventre(_en_bandouliere(fiche, transports)), 1.5)
    return [remplace.get(g["id"], g) for g in transports] + _combat(fiche) + TRAVAIL[fiche["id"]](fiche)


# ---------- fouet et chaîne ----------
def _libre_g(t):
    return corps(t, "hanche_g", (.14, .10, .02), (.5, -.1, -.85), (.2, -1, 0), "repos")


def _une(cles):
    return [sur(t, "prise", "manche", "poing") for t in cles]


def _coup(fiche, ident, fr, en, cles, evenements, buste=(), postures=None, famille="corps_a_corps"):
    d = cles[-1][0]
    return geste(ident, fr, en, famille, d, posture="en_garde", postures=postures or [(0, "en_garde"), (d, "en_garde")],
                 objet_=[_o(c[0], c[1], c[2], c[3], allure=c[4] if len(c) > 4 else "doux") for c in cles], droite=_une((0, d)),
                 gauche=[_libre_g(0), _libre_g(d)], buste=list(buste), evenements=evenements)


def _fouet(fiche, p):
    bas, garde = p["vise"], p["vise"]
    claque = fiche["animations"]["claquer"]["evenements"][0]["son"]

    def claquement(ident, fr, en):
        return _coup(fiche, ident, fr, en,
                     [(0, *bas), (.55, "epaule_d", (.06, -.16, .10), (0, 118, -6)), (.95, "epaule_d", (-.06, -.18, .14), (0, 160, -6)),
                      (1.13, "epaule_d", (.30, -.15, .12), (0, 48, 0), "lineaire"), (1.27, "epaule_d", (.50, -.15, .02), (0, 4, 0), "lineaire"),
                      (1.80, "epaule_d", (.48, -.15, -.02), (0, 0, 0)), (2.6, *bas)],
                     [(1.00, "elan", son(fiche, "coup_dans_le_vide")), (1.50, "claquement", claque), (1.50, "fenetre_d_impact", None)],
                     buste=[(0, 0, 0, 0), (.95, -8, -26, 0), (1.3, 14, 14, 0), (2.6, 0, 0, 0)],
                     postures=[(0, "en_garde"), (.95, "arme_d_elan"), (1.27, "fente"), (1.9, "fente"), (2.6, "en_garde")])

    def cingle(ident, fr, en, s, haut):
        # s = +1 : de la droite vers la gauche ; -1 : revers
        return _coup(fiche, ident, fr, en,
                     [(0, *bas), (.55, "poitrine", (.10 if s < 0 else .04, .16 if s < 0 else -.30, haut), (0, 12, -130 * s)), (.85, "poitrine", (.10 if s < 0 else .04, .18 if s < 0 else -.32, haut), (0, 10, -140 * s)),
                      (1.15, "poitrine", (.46, -.14, haut), (0, 0, 8 * s), "sec"), (1.45, "poitrine", (.30, .04 * s - .08, haut - .04), (0, -6, 70 * s)), (2.4, *bas)],
                     [(.95, "elan", son(fiche, "coup_dans_le_vide")), (1.3, "claquement", claque), (1.3, "fenetre_d_impact", None)],
                     buste=[(0, 0, 0, 0), (.85, 0, -30 * s, 0), (1.2, 8, 20 * s, 0), (2.4, 0, 0, 0)])
    out = [claquement("claquer", "Claquer le fouet", "Crack the whip"), claquement("coup_de_haut", "Coup de haut en bas", "Overhead lash"),
           cingle("taille_droite", "Cingler de droite à gauche", "Forehand lash", 1, -.02), cingle("revers", "Cingler à revers", "Backhand lash", -1, -.02),
           cingle("coup_de_bas", "Cingler aux jambes", "Leg sweep", 1, -.40)]
    d = 2.2
    lover = geste("lover", "Lover le fouet", "Coil the whip", "entretien", d, haut_du_corps=True, objet_=[_o(0, *p["bas"]), _o(.5, *p["manie"]), _o(d, *p["manie"])],
                  droite=_une((0, d)), gauche=[ballant_g(0), corps(.5, "poitrine", (.30, .10, -.18), (.5, -.8, 0), (0, 0, 1), "pince"),
                                               corps(1.0, "poitrine", (.42, .02, -.08), (.5, -.8, 0), (0, 0, 1), "pince"), corps(1.4, "poitrine", (.28, .12, -.20), (.5, -.8, 0), (0, 0, 1), "pince"),
                                               corps(d, "poitrine", (.32, .06, -.16), (.5, -.8, 0), (0, 0, 1), "pince")],
                  tete=[(0, 0, 0, 0), (.5, -6, -22, 0), (d, 0, -18, 0)])
    lover["souple_enroule"] = [[.4, 0.0], [1.9, 1.0]]
    out.append(lover)
    return out


def _chaine(fiche, p):
    garde = p["vise"]

    def tournoie(t, a, haut=.34):                           # le poing au-dessus de la tête : la chaîne passe par-dessus les cheveux
        r = math.radians(a)
        return _o(t, "tete", (.05 + .09 * math.cos(r), -.17 + .09 * math.sin(r), haut), (0, 10, a + 90), allure="lineaire")
    def poignet(t, a, haut=.34):                            # le bout tenu pivote dans le poing : la main suit le cercle sans tourner avec lui
        r = math.radians(a)
        k = corps(t, "tete", (-.015 + .09 * math.cos(r), -.17 + .09 * math.sin(r), haut + .02), (.6, .1, .8), (-.1, 1, 0), "poing")
        k["allure"] = "lineaire"
        return k
    tour = .8
    toupie = geste("tournoyer", "Faire tournoyer la chaîne", "Swirl the chain", "corps_a_corps", tour, posture="en_garde", boucle=True,
                   objet_=[tournoie(tour * i / 8, 360 * i / 8) for i in range(9)], droite=[poignet(tour * i / 8, 360 * i / 8) for i in range(9)], gauche=[_libre_g(0), _libre_g(tour)],
                   evenements=[(.2, "sifflement", fiche["animations"]["balancer"]["evenements"][0]["son"])])

    def fouettee(ident, fr, en, elan, coup, fin, buste):
        return _coup(fiche, ident, fr, en, [(0, *garde), (.45, *elan), (.60, *elan), (.86, *coup, "sec"), (1.10, *fin), (1.9, *garde)],
                     [(.66, "elan", son(fiche, "coup_dans_le_vide")), (.90, "fenetre_d_impact", None)], buste=buste,
                     postures=[(0, "en_garde"), (.55, "arme_d_elan"), (.9, "fente"), (1.9, "en_garde")])
    out = [toupie,
           fouettee("taille_droite", "Coup de droite à gauche", "Forehand swing", ("poitrine", (.02, -.34, .04), (0, 20, -125)), ("poitrine", (.44, -.12, -.04), (0, 0, 20)),
                    ("poitrine", (.26, .10, -.10), (0, -10, 100)), [(0, 0, 0, 0), (.55, 0, -32, 0), (.9, 8, 22, 0), (1.9, 0, 0, 0)]),
           fouettee("revers", "Revers", "Backhand", ("poitrine", (.26, .08, -.18), (0, -14, 130)), ("poitrine", (.46, -.16, -.04), (0, 0, -15)),
                    ("poitrine", (.20, -.38, -.10), (0, -10, -95)), [(0, 0, 0, 0), (.55, 0, 26, 0), (.9, 8, -20, 0), (1.9, 0, 0, 0)]),
           fouettee("coup_de_haut", "Coup de haut en bas", "Overhead", ("tete", (.02, -.27, .18), (0, 145, 0)), ("poitrine", (.48, -.14, -.04), (0, -10, 0)),
                    ("ventre", (.34, -.24, .0), (0, -20, -14)), [(0, 0, 0, 0), (.55, -12, -10, 0), (.9, 26, 8, 0), (1.9, 0, 0, 0)]),
           fouettee("coup_de_bas", "Coup aux jambes", "Leg strike", ("cuisse_d", (-.04, -.22, .10), (0, -20, -120)), ("ventre", (.38, -.16, -.20), (0, -18, 20)),
                    ("ventre", (.22, .04, -.16), (0, -20, 95)), [(0, 0, 0, 0), (.55, 14, -28, 0), (.9, 30, 20, 0), (1.9, 0, 0, 0)])]
    return out


def souples(fiche, transports):
    """Fouet et chaîne : transports communs, coups propres ; toutes les pièces souples sont simulées."""
    p = _poses(fiche)
    garde = geste("garde", "En garde", "Guard", "combat", 2.4, posture="en_garde", boucle=True, respire=1.0, objet_=[_o(0, *p["vise"]), _o(2.4, *p["vise"])],
                  droite=_une((0, 2.4)), gauche=[_libre_g(0), _libre_g(2.4)])
    liste = _posement(list(transports), 1.25) + [garde] + (_fouet if fiche["id"] == "fouet" else _chaine)(fiche, p)
    for g in liste:
        s = dict(SOUPLE[fiche["id"]])
        if fiche["id"] == "fouet":                           # au repos à la ceinture, le fouet est lové
            d = g["duree_s"]
            if g["id"] in ("porter", "courir"):              # en marchant, on le porte lové à la main
                s["enroule"] = [[0, 1.0]]
            elif g["id"] == "sortir":
                s["enroule"] = [[.3, 1.0], [d - .1, 0.0]]
            elif g["id"] == "ranger":
                s["enroule"] = [[.05, 0.0], [.6, 1.0]]
            elif g["id"] == "porter_a_l_epaule":
                s["enroule"] = [[0, 1.0]]
            elif "souple_enroule" in g:
                s["enroule"] = g.pop("souple_enroule")
        g["souple"] = s
        g.pop("animation_objet", None)                       # la simulation remplace les clips de l'arme
    return liste
