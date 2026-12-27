"""Gestes des armes de trait : arc, lance-pierre, arbalète et flèche. Python pur, appelé par `armes_gestes.gestes_arme`.

Arc et lance-pierre se tirent de profil, poignée dans la main gauche, la droite venant à la corde puis au menton. L'arbalète s'épaule comme une
arme longue mais se bande au pied, dans son étrier. La flèche (ou le carreau) suit la main puis la corde : champ `accessoire` du geste, rejoué
par le jeu à partir des événements (`fleche_saisie`, `fleche_encochee`, `decoche`)."""
from gestes import IPS, ballant_g, corps, geste, objet, sur

A_CORDE = ("arc", "lance_pierre")               # tenues de la main droite par la poignée tant qu'on ne tire pas
CORDE = {
    #          animation de la main sur la corde, pièce tirée, allonge, hauteur de la corde, forme de la main, forme sur la poignée
    "arc":          {"os": "encoche", "allonge": .48, "z": 0.0, "forme": "crochet", "poignee": "poignee", "munition": "fleche"},
    "lance_pierre": {"os": "poche", "allonge": .60, "z": .10, "forme": "pince", "poignee": "poing", "munition": "caillou"},
}
SUFFIXES = (("", "arc", "", ""), ("_accroupi", "arc_accroupi", " (accroupi)", " (crouched)"), ("_genou", "arc_genou", " (un genou à terre)", " (kneeling)"))

COUDE_CORDE = (-.15, -1.0, .02)                 # repère du corps (avant rotation) : le coude droit part en arrière, à hauteur d'épaule
COUDE_PRET = (.25, -1.0, -.45)                  # corde au repos devant soi : coude le long du flanc
COUDE_MI = (.30, -1.0, -.20)                    # à mi-course : un peu devant, sans monter au-dessus de la tête ni cacher le visage
COUDE_ARC = (.25, .05, -1.0)                    # coude gauche tourné vers le bas, hors du chemin de la corde
COUDE_CEINTURE = (-.15, -1.0, -.15)             # main à la ceinture : le coude part en arrière, pas sur le côté


def prise(fiche):
    return next(o["pivot"]["m"] for o in fiche["os"] if o["nom"] == "main_gauche")


def poses(fiche):
    """Poses de transport : l'objet placé par sa poignée."""
    g = prise(fiche)
    if fiche["id"] == "arc":
        p = {"bas": ("cuisse_d", (.05, -.07, -.02), (0, -68, 0)), "porte": ("hanche_d", (.18, -.13, -.02), (0, -55, 0)),
             "manie": ("poitrine", (.30, -.12, -.14), (0, -12, -10)), "range": ("dos", (-.07, -.02, -.06), (0, 0, 36)),
             "epaule": ("epaule_d", (.14, -.05, -.02), (0, -30, 0))}
    else:
        p = {"bas": ("hanche_d", (.20, -.03, .0), (0, -8, 0)), "porte": ("poitrine", (.20, -.13, -.10), (20, 0, 0)),
             "manie": ("poitrine", (.28, -.09, -.08), (25, 10, -15)), "range": ("hanche_d", (.04, -.06, -.02), (0, 0, 0)),
             "epaule": ("epaule_d", (.14, -.05, -.02), (0, 0, 0))}
    p["vise"] = p["hanche"] = p["bas"]
    return {k: (*v, g) for k, v in p.items()}


def sortie(fiche):
    """Du dos à la main et retour : (avant de l'épaule, au-dessus d'elle) ; l'arme passe à côté du buste, pas au travers."""
    g = prise(fiche)
    haut = (.02, -.26, .04), (100, 0, 22)
    devant = (.20, -.24, -.24), (20, -42, 0)
    return [objet(.5, "epaule_d", *haut, point=g), objet(.66, "epaule_d", *devant, point=g)], [objet(.24, "epaule_d", *devant, point=g), objet(.42, "epaule_d", *haut, point=g)]


def _coude(k, ou):
    k["coude"] = list(ou)
    return k


def a_corde(fiche, transports):
    """Gestes de l'arc et du lance-pierre. `transports` : les gestes communs, déjà construits."""
    ident = fiche["id"]
    c, g_ = CORDE[ident], prise(fiche)
    arc = ident == "arc"
    clips = fiche["animations"]
    tire = [-c["allonge"] + (0 if arc else .18), 0, c["z"]]                    # la corde tendue, dans le repère de l'arme
    pret = ("menton", (.36, -.20, -.42), (0, -24 if arc else -8, 24 if arc else 0), g_)
    vise = ("menton", (.0, .0, .0 if arc else .012), (0, 0, 6 if arc else 0), tire)
    bas = poses(fiche)["bas"]

    def P(t, pose, allure="doux", dpos=(0, 0, 0), drot=(0, 0, 0)):
        ancre, pos, rot, point = pose
        return objet(t, ancre, [a + b for a, b in zip(pos, dpos)], [a + b for a, b in zip(rot, drot)], point, allure)

    def gauche(t):
        return _coude(sur(t, "main_gauche", "poignee_arc", c["poignee"]), COUDE_ARC)

    def corde(t, clip=None, point=None, coude=COUDE_CORDE):
        return _coude(sur(t, point or c["os"], "corde", c["forme"], suit=clip), coude)

    def poignee_d(t, forme="poing", dz=0.0):
        return sur(t, "main_gauche", "poignee_verticale_d", forme, decalage=(0, 0, dz))

    def fini(g):
        g["arme_posee"] = True              # l'arme reste où le geste la met : une main trop loin de sa prise doit se voir
        return g

    def son_de(clip, depart):
        return [(round(depart + e["temps_s"], 3), e["nom"], e["son"]) for e in clips[clip]["evenements"]]

    out = list(transports)
    for suffixe, posture, quoi, what in SUFFIXES:
        # ---- encocher : la main droite passe l'arme à la gauche, va chercher la munition à la ceinture, la place sur la corde ----
        if arc:
            d = 2.3
            droite = [poignee_d(0), poignee_d(.2, "ouverte", .10), corps(.5, "ventre", (0, -.14, .06), (.55, -.15, -.82), (1, 0, 0), "repos"),
                      _coude(corps(.92, "hanche_d", (-.02, -.07, .16), (-.16, .10, -.98), (1, 0, 0), "pince"), COUDE_CEINTURE),
                      _coude(corps(1.08, "hanche_d", (-.02, -.08, .19), (-.16, .10, -.98), (1, 0, 0), "pince"), COUDE_CEINTURE),
                      _coude(corps(1.36, "hanche_d", (.05, -.20, .42), (-.10, -.20, -.97), (1, 0, 0), "pince"), COUDE_CEINTURE),
                      _coude(corps(1.66, "menton", (.10, -.26, -.36), (.80, -.10, -.58), (0, 0, 1), "pince"), COUDE_PRET),
                      corde(2.0, coude=COUDE_PRET), corde(d, coude=COUDE_PRET)]
            saisie, posee = .92, 2.0
            suit = [[saisie, "main_droite"], [posee, "encoche"]]
            ev = [(saisie, "fleche_saisie", None), (posee, "fleche_encochee", None)]
        else:
            d = 1.9
            droite = [poignee_d(0), poignee_d(.2, "ouverte", .07), corps(.5, "ventre", (0, -.14, .06), (.55, -.15, -.82), (1, 0, 0), "repos"),
                      _coude(corps(.95, "hanche_d", (.10, -.13, -.03), (.15, .15, -.98), (1, 0, 0), "pince"), COUDE_CEINTURE),        # la poche du pantalon
                      _coude(corps(1.15, "hanche_d", (.10, -.13, .01), (.15, .15, -.98), (1, 0, 0), "pince"), COUDE_CEINTURE),
                      corde(1.6, coude=COUDE_PRET), corde(d, coude=COUDE_PRET)]
            suit, ev = [], [(.95, "caillou_saisi", None), (1.6, "caillou_en_poche", None)]
        ecart = (0, -.07, .05) if suffixe else (0, 0, 0)                  # plié, la cuisse monte : la poignée part un peu à côté
        g = geste("encocher" + suffixe, "Encocher" + quoi if arc else "Charger la poche" + quoi, "Nock" + what if arc else "Load the pouch" + what,
                  "rechargement", d, posture=posture,
                  objet_=[P(0, bas, dpos=ecart), P(.5, pret), P(d, pret)], droite=droite, gauche=[ballant_g(0), ballant_g(.12), gauche(.5), gauche(d)],
                  tete=[(0, 0, 0, 0), (.9, -14, -22, 0), (1.3, -8, -14, 0), (d - .3, 0, -16, 0), (d, 0, 0, 0)], evenements=ev)
        if suit:
            g["accessoire"] = {"modele": c["munition"], "suit": suit}
        out.append(fini(g))

        # ---- bander : lever et tendre jusqu'au menton ----
        dur = clips["bander"]["duree_s"]
        d = dur + .5
        g = geste("bander" + suffixe, "Bander et mettre en joue" + quoi, "Draw and aim" + what, "combat", d, posture=posture,
                  objet_=[P(0, pret), P(.62, vise), P(d, vise)],
                  droite=[corde(0, "bander", coude=COUDE_PRET), corde(.45, "bander", coude=COUDE_MI), corde(.95, "bander"), corde(d, "bander")], gauche=[gauche(0), gauche(d)],
                  tete=[(0, 0, 0, 0), (.6, 0, -3, 5), (d, 0, -3, 5)], evenements=son_de("bander", .1), animation_objet=("bander", .1))
        if arc:
            g["accessoire"] = {"modele": "fleche", "suit": [[0, "encoche"]]}
        out.append(fini(g))

        # ---- tenir tendu ----
        g = geste("visee" + suffixe, "Tenir bandé" + quoi, "Hold at full draw" + what, "combat", 3.0, posture=posture, boucle=True, respire=.35,
                  objet_=[P(0, vise), P(1.1, vise, dpos=(0, .004, .003)), P(2.1, vise, dpos=(0, -.003, -.002)), P(3.0, vise)],
                  droite=[corde(0, "bander"), corde(3.0, "bander")], gauche=[gauche(0), gauche(3.0)], tete=[(0, 0, -3, 5), (3.0, 0, -3, 5)],
                  animation_objet=("bander", -10.0))
        if arc:
            g["accessoire"] = {"modele": "fleche", "suit": [[0, "encoche"]]}
        out.append(fini(g))

        # ---- décocher : les doigts s'ouvrent, la main file en arrière, l'arc bascule dans la main ----
        lache, d = .15, 1.2
        saut = P(.25, vise, "sec", dpos=(.035, 0, -.012), drot=(0, -4, 0))
        bascule = P(.62, vise, dpos=(.05, -.02, -.055), drot=(0, -32 if arc else -10, 10 if arc else 0))
        g = geste("decocher" + suffixe, "Décocher" + quoi if arc else "Lâcher la poche" + quoi, "Release" + what, "combat", d, posture=posture,
                  objet_=[P(0, vise), P(lache, vise), saut, bascule, P(d, pret)],
                  droite=[corde(0, "tirer"), corde(lache, point=tire),
                          _coude(corps(.30, "menton", (-.11, -.05, -.02), (.75, .50, .10), (0, 0, 1), "repos", "sec"), COUDE_CORDE),
                          _coude(corps(.70, "menton", (-.13, -.07, -.04), (.75, .50, .0), (0, 0, 1), "repos"), COUDE_CORDE),
                          _coude(corps(d, "ventre", (.06, -.16, -.02), (.55, .1, -.83), (1, 0, 0), "repos"), COUDE_PRET)],
                  gauche=[gauche(0), gauche(d)], tete=[(0, 0, -3, 5), (.6, 0, -3, 5), (d, 0, 0, 0)],
                  buste=[(0, 0, 0, 0), (lache, 0, 0, 0), (.3, -1, -4, 0), (d, 0, 0, 0)],
                  evenements=son_de("tirer", lache), animation_objet=("tirer", lache))
        if arc:
            g["accessoire"] = {"modele": "fleche", "suit": [[0, "encoche"], [lache + .02, None]]}
        out.append(fini(g))

        # ---- détendre sans tirer ----
        dur = clips["detendre"]["duree_s"]
        d = dur + .45
        g = geste("debander" + suffixe, "Détendre sans tirer" + quoi, "Let down" + what, "combat", d, posture=posture,
                  objet_=[P(0, vise), P(.3, vise), P(d, pret)],
                  droite=[corde(0, "detendre"), corde(.3, "detendre"), corde(.72, "detendre", coude=COUDE_MI), corde(d, "detendre", coude=COUDE_PRET)], gauche=[gauche(0), gauche(d)],
                  tete=[(0, 0, -3, 5), (d, 0, 0, 0)], animation_objet=("detendre", .1))
        if arc:
            g["accessoire"] = {"modele": "fleche", "suit": [[0, "encoche"]]}
        out.append(fini(g))
    return out


# ------------------------------------------------------------------ arbalète
def arbalete(fiche, transports, a_feu, tenue, pose):
    """L'arbalète s'épaule comme une arme longue (`transports` et `a_feu` calculés sur une copie de sa fiche) ; on la bande au pied.
    `tenue` : prises des deux mains ; `pose` : poses d'arme longue."""
    clips = fiche["animations"]
    armee = ("encocher", -10.0)                      # corde accrochée, carreau en place
    lachee = ("tirer", -10.0)                        # corde au repos, rainure vide
    out = []
    for g in transports:
        g["animation_objet"] = {"nom": lachee[0], "depart_s": lachee[1]}
        out.append(g)
    for g in a_feu:
        if g["id"].startswith("enrayage"):
            continue
        anim = g.get("animation_objet")
        if anim and anim["nom"] == "tir":
            anim["nom"] = "tirer"
        elif not anim:
            nom, depart = lachee if g["id"] == "coup_de_crosse" else armee
            g["animation_objet"] = {"nom": nom, "depart_s": depart}
        if g["id"].startswith("tirer") and g["id"] not in ("tirer_par_dessus", "tirer_a_l_aveugle"):
            g["id"] = g["id"].replace("tirer", "decocher", 1)
            g["nom"] = {"fr": g["nom"]["fr"].replace("Tirer", "Décocher"), "en": g["nom"]["en"].replace("Fire", "Loose")}
        out.append(g)

    def P(t, p, allure="doux"):
        ancre, pos, rot = p[:3]
        return objet(t, ancre, pos, rot, p[3] if len(p) > 3 else None, allure)

    # ---- bander : arbalète debout sur le nez, pied droit dans l'étrier, les deux mains tirent la corde en se relevant ----
    etrier = ("monde", (.33, -.10, .082), (0, -90, 180), [.668, 0, .002])

    def corde(t, cote):
        k = sur(t, "encoche", f"tirette_{cote}", "crochet", decalage=(0, .058 if cote == "d" else -.058, 0), suit="armer")
        return _coude(k, (-.1, -1.0 if cote == "d" else 1.0, .15))

    d, tire0 = 3.9, 1.45

    def crosse(t):                                    # la gauche retient l'arbalète par la crosse, à hauteur de ceinture
        return _coude(sur(t, [-.19, 0, -.035], "fut_debout_g", "poing"), (.1, 1.0, -.2))

    def cuisse(t):                                    # la droite lâche le pontet le temps de poser l'étrier
        return corps(t, "hanche_d", (.12, -.05, -.10), (.35, .05, -.94), (0, 1, 0), "repos")
    ev = [(round(tire0 + e["temps_s"], 3), e["nom"], e["son"]) for e in clips["armer"]["evenements"]]
    g = geste("bander", "Bander au pied (étrier)", "Span with the foot stirrup", "rechargement", d,
              objet_=[P(0, pose["bas"]), P(.75, etrier), P(3.05, etrier), P(d, pose["bas"])],
              postures=[(0, "debout"), (.75, "etrier"), (1.35, "etrier_bas"), (1.55, "etrier_bas"), (2.45, "etrier_haut"), (2.6, "etrier_haut"), (3.05, "etrier"), (d, "debout")],
              droite=[tenue.droite(0, "pontet"), cuisse(.55), cuisse(.8), corde(1.35, "d"), corde(2.5, "d"), cuisse(3.1), tenue.droite(d, "pontet")],
              gauche=[tenue.gauche(0), crosse(.45), crosse(.9), corde(1.35, "g"), corde(2.5, "g"), crosse(3.05), crosse(3.45), tenue.gauche(d)],
              tete=[(0, 0, 0, 0), (1.3, 0, -30, 0), (2.5, 0, -22, 0), (d, 0, 0, 0)], evenements=ev, animation_objet=("armer", tire0))
    g["arme_posee"] = True
    out.append(g)

    # ---- encocher : le carreau pris à la ceinture et couché dans la rainure ----
    pret = ("ventre", (.11, -.11, .12), (16, 10, 0))
    d, saisi, pose_ = 2.0, .6, 1.2
    g = geste("encocher", "Poser le carreau", "Load the bolt", "rechargement", d, haut_du_corps=True,
              objet_=[P(0, pose["bas"]), P(.45, pret), P(1.6, pret), P(d, pose["bas"])],
              droite=[tenue.droite(0, "pontet"), corps(saisi, "hanche_d", (.04, -.05, .14), (-.15, .10, -.98), (1, 0, 0), "pince"),
                      sur(pose_, [.29, 0, .062], "cote_d", "pince"), sur(pose_ + .2, [.29, 0, .062], "cote_d", "pince"), tenue.droite(d, "pontet")],
              gauche=[tenue.gauche(0), tenue.gauche(d)], tete=[(0, 0, 0, 0), (.6, -10, -22, 0), (1.3, -6, -20, 0), (d, 0, 0, 0)],
              evenements=[(saisi, "carreau_saisi", None), (pose_, "carreau_pose", None)],
              animation_objet=("encocher", pose_ - 12 / IPS))
    g["accessoire"] = {"modele": "fleche", "echelle": [.40, 1, 1], "suit": [[saisi, "main_droite"], [pose_, None]]}
    g["arme_posee"] = True
    out.append(g)
    return out
