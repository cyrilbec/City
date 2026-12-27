"""Vocabulaire des gestes d'un personnage qui manipule un objet (arme ou autre). Python pur : sert au catalogue, à l'animateur
(`gestes_animer.py`) et peut être relu par le jeu. Format : `docs/GESTES.md`.

Repère du personnage : x devant lui, y à sa gauche, z en haut, origine au sol sous le bassin (mètres, personne de 1,75 m).
Repère de l'objet : le sien (pour une arme : x vers la bouche ou la pointe, z en haut, origine dans la main droite). Au repos l'un et l'autre
ont la même orientation ; rotations en degrés (lacet : + vers la gauche ; tangage : + le bout se lève ; roulis : autour de x)."""

IPS = 30

# Repères du corps, recalculés à chaque image sur le squelette posé.
ANCRES = {
    "monde": "origine au sol",
    "sol": "au sol devant la main droite",
    "bassin": "bassin",
    "hanche_d": "à la ceinture, côté droit", "hanche_g": "à la ceinture, côté gauche", "ventre": "devant la ceinture",
    "poitrine": "devant le sternum",
    "epaule_d": "épaule droite", "epaule_g": "épaule gauche",
    "tete": "base du crâne", "oeil": "œil droit",
    "creux": "creux de l'épaule droite : la plaque de couche d'une arme épaulée s'y cale ; la tête descend alors jusqu'à la ligne de visée",
    "menton": "sous l'œil droit, au coin de la bouche : la main qui tend un arc ou un lance-pierre vient s'y poser",
    "joue": "à hauteur et à l'aplomb de l'œil droit, en arrière au droit de l'épaule : la ligne de visée d'une arme épaulée y passe",
    "dos": "entre les omoplates, derrière", "cuisse_d": "le long de la cuisse droite", "cuisse_g": "le long de la cuisse gauche",
}

# Postures : bassin = (avancée, hauteur en fraction de la hauteur au repos), bascule du bassin vers l'avant, buste (degrés), pieds (x, y, z),
# direction des genoux. `z` des pieds : None = à sa hauteur de repos.
POSTURES = {
    "debout": {"bassin": (0.0, .985), "bascule": 0, "lacet": 0, "buste": 0, "pied_d": (-.02, -.12, None), "pied_g": (.04, .12, None), "genou": (1, 0, 0)},
    "en_garde": {"bassin": (0.0, .95), "bascule": 0, "lacet": -36, "buste": 7, "pied_d": (-.20, -.17, None), "pied_g": (.22, .13, None), "genou": (1, 0, 0)},
    "ramasse": {"bassin": (-.16, .40), "talon": .07, "pointe": 48, "bascule": 54, "lacet": -10, "buste": 76, "pied_d": (-.14, -.17, None), "pied_g": (.16, .16, None), "genou": (1, 0, .2)},
    "penche": {"bassin": (-.18, .43), "bascule": 40, "lacet": -10, "buste": 66, "pied_d": (-.14, -.17, None), "pied_g": (.16, .16, None), "genou": (1, 0, .2)},
    "fente": {"bassin": (.11, .90), "bascule": 0, "lacet": -22, "buste": 12, "pied_d": (-.20, -.17, None), "pied_g": (.22, .13, None), "genou": (1, 0, 0)},
    "arme_d_elan": {"bassin": (-.07, .94), "bascule": 0, "lacet": -46, "buste": 3, "pied_d": (-.20, -.17, None), "pied_g": (.22, .13, None), "genou": (1, 0, 0)},
    "accroupi": {"bassin": (-.10, .60), "bascule": 14, "lacet": -32, "buste": 16, "pied_d": (-.12, -.18, None), "pied_g": (.20, .17, None), "genou": (1, 0, .2)},
    "genou": {"bassin": (-.04, .52), "bascule": 4, "lacet": -36, "buste": 8, "pied_d": (-.44, -.13, .13), "pied_g": (.32, .16, None), "genou": (.6, 0, -.8)},
    "couche": {"bassin": (-.12, .17), "bascule": 84, "lacet": -18, "buste": -28, "pied_d": (-.91, .08, .09), "pied_g": (-.84, .50, .09), "genou": (0, 0, -1)},
}
# de profil pour les armes de trait : épaules dans l'axe du tir, gauche devant ; `tourne_d` / `tourne_g` : lacet des pieds
POSTURES.update({
    "arc": {"bassin": (0.0, .975), "bascule": 0, "lacet": -85, "buste": 0, "pied_d": (-.24, -.04, None), "pied_g": (.24, .02, None), "genou": (.15, -1, 0), "tourne_d": -82, "tourne_g": -55},
    "arc_accroupi": {"bassin": (-.02, .62), "bascule": 0, "lacet": -82, "buste": 6, "pied_d": (-.24, -.02, None), "pied_g": (.26, -.04, None), "genou": (.2, -1, .1), "tourne_d": -80, "tourne_g": -55},
    "arc_genou": {"bassin": (-.06, .55), "bascule": 0, "lacet": -82, "buste": 3, "pied_d": (-.40, .02, .12), "pied_g": (.30, -.10, None), "genou": (.3, -.8, -.5), "tourne_d": -20, "tourne_g": -45},
    # arbalète à étrier : le pied droit passe dans l'étrier posé au sol, le buste descend chercher la corde
    "etrier": {"bassin": (-.09, .92), "bascule": 16, "lacet": 0, "buste": 24, "pied_d": (.24, -.10, None), "pied_g": (-.06, .17, None), "genou": (1, 0, 0)},
    "etrier_bas": {"bassin": (-.17, .52), "bascule": 40, "lacet": 0, "buste": 60, "pied_d": (.24, -.10, None), "pied_g": (-.08, .21, None), "genou": (1, 0, .15)},
    "etrier_haut": {"bassin": (-.15, .66), "bascule": 34, "lacet": 0, "buste": 50, "pied_d": (.24, -.10, None), "pied_g": (-.08, .21, None), "genou": (1, 0, .1)},
})
# au manche des outils
POSTURES.update({
    "outil_penche": {"bassin": (-.08, .88), "bascule": 14, "lacet": -18, "buste": 24, "pied_d": (-.22, -.17, None), "pied_g": (.26, .14, None), "genou": (1, 0, 0)},
    "outil_bas": {"bassin": (-.06, .76), "bascule": 24, "lacet": -18, "buste": 40, "pied_d": (-.22, -.17, None), "pied_g": (.26, .14, None), "genou": (1, 0, .1)},
    "outil_fauche": {"bassin": (-.05, .86), "bascule": 13, "lacet": 0, "buste": 24, "pied_d": (.02, -.24, None), "pied_g": (.10, .24, None), "genou": (1, 0, 0)},
    "outil_pagaie": {"bassin": (-.06, .88), "bascule": 10, "lacet": 6, "buste": 14, "pied_d": (-.10, -.16, None), "pied_g": (.20, .15, None), "genou": (1, 0, 0)},
})
POSTURES["outil_fauche_garde"] = dict(POSTURES["outil_fauche"], pied_d=POSTURES["en_garde"]["pied_d"], pied_g=POSTURES["en_garde"]["pied_g"])   # sans bouger les pieds
NOMS_POSTURES = {"outil_fauche_garde": ("campé, buste en avant", "braced, leaning in"), "outil_penche": ("penché sur l'outil", "leaning on the tool"), "outil_bas": ("bas sur l'outil", "low on the tool"),
                 "outil_fauche": ("jambes écartées, buste en avant", "mowing stance"), "outil_pagaie": ("genoux souples", "paddling stance"),
                 "debout": ("debout", "standing"), "en_garde": ("debout, en position", "standing, braced"), "accroupi": ("accroupi", "crouched"), "fente": ("en fente", "lunging"), "arme_d_elan": ("sur l'arrière", "wound up"),
                 "penche": ("penché vers le sol", "bent to the ground"),
                 "ramasse": ("courbé pour atteindre le sol", "bent down to reach the ground"),
                 "arc": ("de profil", "side on"), "arc_accroupi": ("accroupi", "crouched"), "arc_genou": ("un genou à terre", "kneeling"),
                 "genou": ("un genou à terre", "kneeling"), "couche": ("couché", "prone")}

# Formes de main : flexion (degrés) des trois phalanges, pouce puis index à auriculaire.
def _main(pouce, index, autres):
    return [pouce, index, autres, autres, autres]


MAINS = {
    "ouverte": _main((0, 0, 0), (0, 4, 2), (2, 6, 3)),
    "repos": _main((6, 10, 10), (15, 22, 12), (22, 28, 16)),
    "poing": _main((18, 35, 45), (70, 95, 60), (75, 100, 65)),
    "poignee": _main((15, 22, 28), (55, 75, 45), (62, 82, 50)),
    "detente": _main((15, 22, 28), (28, 42, 22), (62, 82, 50)),
    "pontet": _main((15, 22, 28), (6, 6, 4), (62, 82, 50)),
    "fut": _main((4, 8, 8), (36, 42, 24), (40, 46, 26)),
    "pince": _main((14, 26, 22), (44, 52, 30), (62, 72, 42)),
    "boule": _main((12, 24, 26), (42, 52, 32), (46, 56, 34)),
    "plate": _main((8, 4, 0), (4, 2, 0), (4, 2, 0)),
    # trois doigts qui crochètent une corde, auriculaire et pouce au repos
    "crochet": [(10, 18, 14), (8, 82, 62), (10, 88, 66), (12, 82, 60), (30, 55, 35)],
}

# Prises : orientation d'une main sur un objet, dans le repère de l'objet : (sens des doigts, côté du pouce).
PRISES = {
    "pistolet": ((.97, 0, -.25), (.25, 0, .97)),            # crosse de pistolet, paume contre le dos de la crosse
    "crosse": ((.80, .10, -.58), (.55, 0, .83)),            # poignée d'une crosse de fusil
    "manche": ((0, 0, -1), (1, 0, 0)),                      # manche tenu pouce côté lame
    "manche_inverse": ((0, 0, -1), (-1, 0, 0)),             # lame vers le bas du poing
    "fut": ((.18, -1, .05), (1, 0, .18)),                   # main gauche en berceau sous le fût
    "soutien": ((.72, -.66, -.2), (.3, 0, .95)),            # main gauche qui enveloppe la droite
    "dessus": ((.2, .9, -.35), (.9, -.2, 0)),               # main gauche par-dessus une pièce
    "cote_d": ((.9, .35, -.2), (.2, 0, 1)),                 # main droite sur le côté d'une pièce (verrou, levier)
    "poignee_verticale_d": ((1, .1, 0), (0, 0, 1)),
    "poignee_verticale_g": ((1, -.1, 0), (0, 0, 1)),
    "corde": ((1, .10, 0), (0, 0, 1)),                      # main droite à la corde d'un arc : doigts vers la cible, paume contre le visage
    "poignee_arc": ((.80, -.58, -.10), (0, 0, 1)),          # main gauche autour d'une poignée verticale tenue à bout de bras
    "tirette_d": ((.15, 0, -1), (0, -1, 0)),                 # arbalète debout sur le nez : les doigts sous la corde, les pouces en dehors
    "tirette_g": ((.15, .4, -.9), (0, 1, 0)),
    "fut_debout_g": ((1, -.2, .1), (0, -1, .3)),                # main gauche autour du fût d'une arbalète debout
    "culasse_g": ((1, -.2, -.25), (0, -1, 0)),              # main gauche à plat sur la culasse d'un canon, devant elle
    "faux": ((0, -1, 0), (1, 0, 0)),                        # poignées d'une faux, lame couchée
    "faux_debout": ((0, 0, 1), (1, 0, 0)),                  # poignée d'une faux plantée debout
    "pommeau": ((0, 0, 1), (0, 1, 0)),                      # main droite posée sur la béquille d'une rame
    "rame_g": ((0, 1, 0), (-1, 0, 0)),                      # main gauche basse sur une rame : les doigts passent devant le manche
}

# décalage de la paume au point tenu : (le long des doigts, en parts de la paume ; vers la paume, mètres)
PAUMES = {"pince": (1.45, .012), "crochet": (1.22, .014)}
# flèche ou carreau tenu par son talon dans la main droite, pointe dans le sens des doigts : (mètres le long des doigts, côté paume)
TALON_EN_MAIN = (.110, .014)

# Squelettes reconnus : rôle -> os. Les directions sont lues sur la pose de repos : aucun axe d'os n'est supposé.
def _rocketbox():
    d = {"bassin": "Bip01 Pelvis", "colonne": ("Bip01 Spine1", "Bip01 Spine2"), "cou": "Bip01 Neck", "tete": "Bip01 Head"}
    for c, k in (("d", "R"), ("g", "L")):
        d.update({f"clavicule_{c}": f"Bip01 {k} Clavicle", f"bras_{c}": f"Bip01 {k} UpperArm", f"avant_{c}": f"Bip01 {k} Forearm",
                  f"main_{c}": f"Bip01 {k} Hand", f"cuisse_{c}": f"Bip01 {k} Thigh", f"jambe_{c}": f"Bip01 {k} Calf", f"pied_{c}": f"Bip01 {k} Foot",
                  f"doigts_{c}": tuple(tuple(f"Bip01 {k} Finger{i}{j}" for j in ("", "1", "2")) for i in range(5))})
    return d


def _mannequin():
    d = {"bassin": "pelvis", "colonne": ("spine_02", "spine_03", "spine_04"), "cou": "neck_01", "tete": "head"}
    for c, k in (("d", "r"), ("g", "l")):
        d.update({f"clavicule_{c}": f"clavicle_{k}", f"bras_{c}": f"upperarm_{k}", f"avant_{c}": f"lowerarm_{k}", f"main_{c}": f"hand_{k}",
                  f"cuisse_{c}": f"thigh_{k}", f"jambe_{c}": f"calf_{k}", f"pied_{c}": f"foot_{k}",
                  f"doigts_{c}": tuple(tuple(f"{n}_0{j}_{k}" for j in (1, 2, 3)) for n in ("thumb", "index", "middle", "ring", "pinky"))})
    return d


SQUELETTES = {"rocketbox": _rocketbox(), "mannequin_unreal": _mannequin()}       # le mannequin n'a pas encore été essayé


# ---------- écrire un geste ----------
def objet(t, ancre, pos=(0, 0, 0), rot=(0, 0, 0), point=None, allure="doux"):
    """Pose de l'objet : son point `point` (son origine par défaut) est mis à `ancre` + pos, tourné de rot."""
    k = {"t": round(t, 3), "ancre": ancre, "pos": [round(v, 4) for v in pos], "rot": list(rot)}
    if point is not None:
        k["point"] = point
    if allure != "doux":
        k["allure"] = allure
    return k


def sur(t, point, prise, forme, decalage=(0, 0, 0), suit=None, allure="doux"):
    """Une main sur l'objet. `point` : "prise", "main_gauche", "bouche", "crosse", "visee", un os, ou [x, y, z] ; `suit` : animation de l'arme
    dont la main accompagne la pièce nommée par `point`."""
    k = {"t": round(t, 3), "sur": point, "prise": prise, "forme": forme}
    if any(decalage):
        k["decalage"] = list(decalage)
    if suit:
        k["suit"] = suit
    if allure != "doux":
        k["allure"] = allure
    return k


def corps(t, ancre, pos=(0, 0, 0), doigts=(0, 0, -1), pouce=(1, 0, 0), forme="repos", allure="doux"):
    """Une main libre, placée par rapport au corps : `doigts` et `pouce` en repère du personnage."""
    k = {"t": round(t, 3), "ancre": ancre, "pos": list(pos), "doigts": list(doigts), "pouce": list(pouce), "forme": forme}
    if allure != "doux":
        k["allure"] = allure
    return k


def ballant_d(t):
    return corps(t, "cuisse_d", (0.02, -.05, .02), (0, .05, -1), (1, 0, 0))


def ballant_g(t):
    return corps(t, "cuisse_g", (0.02, .05, .02), (0, -.05, -1), (1, 0, 0))


def geste(ident, fr, en, famille, duree, posture="debout", boucle=False, objet_=(), droite=(), gauche=(), buste=(), tete=(), evenements=(),
          animation_objet=None, haut_du_corps=False, respire=0.0, postures=()):
    """Un geste complet. `buste` : [t, pencher, tourner, incliner] ; `tete` : [t, lacet, tangage, roulis] (degrés, ajoutés à la posture).
    `evenements` : [t, nom, son]. `haut_du_corps` : se superpose à la marche. `respire` : amplitude de la respiration des boucles."""
    g = {"id": ident, "nom": {"fr": fr, "en": en}, "famille": famille, "posture": posture, "duree_s": round(duree, 3), "boucle": boucle,
         "haut_du_corps": haut_du_corps, "objet": list(objet_), "droite": list(droite), "gauche": list(gauche),
         "buste": [list(k) for k in buste], "tete": [list(k) for k in tete], "evenements": [list(e) for e in evenements]}
    if animation_objet:
        g["animation_objet"] = {"nom": animation_objet[0], "depart_s": round(animation_objet[1], 3)}
    if respire:
        g["respire"] = respire
    if postures:                            # [t, posture] : la posture change pendant le geste (`posture` : celle du début)
        g["postures"] = [list(k) for k in postures]
    return g
