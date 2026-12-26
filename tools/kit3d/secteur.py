"""Les objets du secteur d'essai (village sur pilotis du bayou) : repère, parties mobiles, pivots, prises et animations.

Données lues par pret.py. Points donnés dans le repère du gabarit (face à -y, origine au sol) et passés par P() dans le repère
de l'objet : x devant le personnage qui s'en sert, y à sa gauche, z en haut. « cap » est le quart de tour qui l'y amène.
"""

IPS = 30


def _courbe(cles, n):
    """Une valeur par image, interpolation cubique monotone : la vitesse ne s'annule qu'aux bouts et aux rebonds, pas à
    chaque clé (sinon le mouvement s'arrête et repart, ce qui fait un à-coup). Avec une clé par image, l'objet et les
    mains du personnage (`gestes_animer.py`) suivent exactement la même courbe."""
    x, y = [k for k, _ in cles], [v for _, v in cles]
    s = [(y[i + 1] - y[i]) / max(x[i + 1] - x[i], 1e-6) for i in range(len(x) - 1)]
    d = [0.0] + [2 * a * b / (a + b) if a * b > 0 else 0.0 for a, b in zip(s, s[1:])] + [0.0]
    out, i = [], 0
    for k in range(n + 1):
        while i < len(x) - 2 and k > x[i + 1]:
            i += 1
        h = max(x[i + 1] - x[i], 1e-6)
        u = min(max((k - x[i]) / h, 0.0), 1.0)
        v = (y[i] * (1 + 2 * u) * (1 - u) ** 2 + d[i] * h * u * (1 - u) ** 2 + y[i + 1] * u * u * (3 - 2 * u) + d[i + 1] * h * u * u * (u - 1))
        out.append([k, round(v, 5)])
    return out


def _anim(duree, *pistes):
    """pistes : (os, type, axe, [(instant en part de la durée, valeur)])."""
    n = int(round(duree * IPS))
    return dict(images=n, duree_s=round(n / IPS, 3), pistes=[dict(os=o, type=t, axe=a, cles=_courbe([(int(round(u * n)), v) for u, v in c], n)) for o, t, a, c in pistes])


def chaise(P, v, m):
    d, g = P(-0.188, 0.236, 0.75), P(0.188, 0.236, 0.75)
    return dict(categorie="objet_porte", mains=2, posture="assis", rangement="pose_au_sol", origine=d, origine_texte="main droite, sur le montant droit du dossier",
                prises=dict(main_droite=d, main_gauche=g, assise=P(0, -0.01, 0.47), dossier=P(0, 0.25, 0.86)), sons=["chaise_tiree", "bois_pose", "paille_craque"])


def banc(P, v, m):
    w, h = v["largeur"], v["hauteur"]
    return dict(categorie="arme_de_position", mains=0, posture="assis", rangement="fixe",
                prises=dict(assise_1=P(-w * 0.3, 0, h), assise_2=P(0, 0, h), assise_3=P(w * 0.3, 0, h)), sons=["bois_craque"], note="Trois places assises.")


def table(P, v, m):
    w, p, h = v["largeur"], v["profondeur"], v["hauteur"]
    return dict(categorie="arme_de_position", mains=2, posture="debout", rangement="fixe",
                prises=dict(main_droite=P(w * 0.18, -p / 2 + 0.08, h), main_gauche=P(-w * 0.18, -p / 2 + 0.08, h), milieu=P(0, -p * 0.2, h)), sons=["bois_pose", "chiffon"])


def seau(P, v, m):
    d = P(0, 0, 0.445)
    return dict(categorie="objet_porte", mains=1, posture="debout", rangement="pose_au_sol", origine=d, origine_texte="main droite, au milieu de l'anse levée",
                parties=["anse"], pivots=dict(anse=P(0, 0, 0.303)),
                prises=dict(main_droite=d, main_gauche=P(-0.1, 0.02, 0.01), fond=P(0, 0, 0)),
                os=dict(anse=dict(pivot=P(0, 0, 0.303), mobile=True, centre=d)),
                animations=dict(rabattre_anse=_anim(0.6, ("anse", "rotation", "x", [(0, 0), (0.3, -20), (0.52, -62), (0.68, -109), (0.8, -97), (0.91, -108), (1, -106)])),
                                relever_anse=_anim(0.4, ("anse", "rotation", "x", [(0, -106), (0.22, -98), (0.62, -34), (0.86, 4), (1, 0)]))),
                sons=["anse_tinte", "seau_pose", "eau_versee"])


def caisse(P, v, m):
    lx, ly, h = v["largeur"], v["profondeur"], v["hauteur"]
    d, g = P(lx / 2 + 0.036, 0, h * 0.545), P(-lx / 2 - 0.036, 0, h * 0.545)
    moraillon, charniere = P(0, -ly / 2 - 0.022, h + 0.02), P(0, ly / 2 + 0.02, h + 0.002)
    return dict(categorie="objet_porte", mains=2, posture="debout", rangement="pose_au_sol", origine=d, origine_texte="main droite, dans la poignée de corde droite",
                parties=["couvercle"], pivots=dict(couvercle=charniere),
                prises=dict(main_droite=d, main_gauche=g, moraillon=moraillon),
                os=dict(couvercle=dict(pivot=charniere, mobile=True), moraillon=dict(parent="couvercle", pivot=moraillon)),
                animations=dict(ouvrir_couvercle=_anim(1.6, ("couvercle", "rotation", "y", [(0, 0), (0.1, 0), (0.2, 3), (0.5, 56), (0.8, 110), (0.88, 101), (0.95, 107), (1, 106)])),
                                fermer_couvercle=_anim(1.2, ("couvercle", "rotation", "y", [(0, 106), (0.22, 96), (0.55, 66), (0.82, 0), (0.89, 4.5), (0.95, 0), (1, 0)]))),
                sons=["couvercle_grince", "couvercle_claque", "caisse_posee"])


def tonneau(P, v, m):
    H, D = v["hauteur"], v["diametre"]
    r = D / 2 - 0.05
    return dict(categorie="objet_porte", mains=2, posture="debout", rangement="pose_au_sol",
                prises=dict(main_droite=P(-r * 0.75, -r * 0.62, H), main_gauche=P(-r * 0.75, r * 0.62, H), centre=P(0, 0, H / 2)),
                sons=["tonneau_bascule", "tonneau_roule", "tonneau_pose"], note="Se bascule sur le chant et se roule ; couché, il se pousse.")


def lanterne(P, v, m):
    d, piv = P(0, 0, 0.402), P(0, 0, 0.245)
    return dict(categorie="objet_porte", mains=1, posture="debout", rangement="pose_au_sol", origine=d, origine_texte="main droite, au milieu de l'anse levée",
                parties=["anse", "globe", "molette"], pivots=dict(anse=piv, globe=P(0, 0, 0.11), molette=P(0, -0.114, 0.098)),
                prises=dict(main_droite=d, molette=P(0, -0.122, 0.098), fond=P(0, 0, 0)),
                os=dict(anse=dict(pivot=piv, mobile=True, centre=d), globe=dict(pivot=P(0, 0, 0.11), mobile=True), molette=dict(pivot=P(0, -0.114, 0.098), mobile=True)),
                animations=dict(rabattre_anse=_anim(0.5, ("anse", "rotation", "x", [(0, 0), (0.3, -14), (0.55, -50), (0.72, -83), (0.83, -73), (0.93, -82), (1, -80)])),
                                allumer=_anim(2.0, ("globe", "translation", "z", [(0, 0), (0.12, 0), (0.3, 0.026), (0.36, 0.024), (0.66, 0.024), (0.8, 0), (0.85, 0.0022), (0.9, 0), (1, 0)]),
                                              ("molette", "rotation", "y", [(0, 0), (0.62, 0), (0.95, 220), (1, 210)]),
                                              ("globe", "rotation", "x", [(0, 0), (0.28, 0), (0.42, 2.6), (0.55, -1.8), (0.68, 0.6), (0.8, 0), (1, 0)]))),
                sons=["anse_tinte", "allumette", "globe_verre", "lanterne_posee"], note="Lumière à placer en (0, 0, 0.17) au-dessus du sol du SM.")


def nasse(P, v, m):
    R, L, z = 0.17, 0.66, 0.175
    d, charniere = P(0, 0, z + R + 0.092), P(0.14, -0.009, z + R + 0.006)
    return dict(categorie="objet_porte", mains=1, posture="debout", rangement="pose_au_sol", origine=d, origine_texte="main droite, au milieu de l'anse de corde",
                parties=["trappe"], pivots=dict(trappe=charniere),
                prises=dict(main_droite=d, main_gauche=P(-L / 2, 0, z - 0.06), trappe=P(0.14, -0.14, z + 0.1)),
                os=dict(trappe=dict(pivot=charniere, mobile=True), crochet=dict(parent="trappe", pivot=P(0.14, -0.15, z + 0.1))),
                animations=dict(ouvrir_trappe=_anim(0.8, ("trappe", "rotation", "x", [(0, 0), (0.12, -7), (0.22, -5), (0.55, -62), (0.8, -116), (0.9, -100), (0.96, -108), (1, -106)])),
                                fermer_trappe=_anim(0.6, ("trappe", "rotation", "x", [(0, -106), (0.35, -88), (0.65, -48), (0.82, 0), (0.89, -9), (0.95, 0), (1, 0)]))),
                sons=["grillage_tinte", "eau_plouf", "eau_ruisselle"])


def pirogue(P, v, m):
    return dict(categorie="arme_de_position", mains=2, posture="assis_pirogue", rangement="a_flot_ou_tiree_sur_la_berge", detaches=["pagaie"],
                prises=dict(banc_arriere=P(0, 0.7, 0.2), banc_avant=P(0, -0.7, 0.2), main_droite=P(-0.11, 2.0, 0.41), main_gauche=P(0.11, 2.0, 0.41), poupe=P(0, 2.08, 0.42)),
                sons=["coque_cogne", "eau_clapot", "coque_glisse"], note="Ligne de flottaison vers z = 0,10 m. La pagaie est un objet à part (secteur_pagaie).")


def pagaie(P, v, m):
    d, g = P(0, 0, 0.83), P(0, 0, 1.405)
    return dict(categorie="objet_porte", mains=2, posture="assis_pirogue", rangement="dans_la_pirogue", origine=d, origine_texte="main basse, sur le manche (main droite à tribord)",
                prises=dict(main_droite=d, main_gauche=g, pelle=P(0, 0, 0.28)), sons=["pagaie_plouf", "pagaie_egoutte", "pagaie_cogne"])


def porte(P, v, m):
    w, e, z0 = 0.91, 0.018, 0.045
    gond, pivot_loquet = P(-w / 2 - 0.004, e + 0.012, 1.0), P(w / 2 - 0.275, -e - 0.022, z0 + 1.098)
    poignee, bout = P(w / 2 - 0.11, -e - 0.056, z0 + 0.95), P(w / 2 - 0.05, -e - 0.014, z0 + 1.076)
    return dict(categorie="arme_de_position", mains=1, posture="debout", rangement="fixe", parties=["vantail", "loquet"], parents=dict(loquet="vantail"),
                pivots=dict(vantail=gond, loquet=pivot_loquet), collisions_parties={-1: "vantail"},
                prises=dict(main_droite=poignee, loquet=bout),
                os=dict(vantail=dict(pivot=gond, mobile=True), loquet=dict(parent="vantail", pivot=pivot_loquet, mobile=True),
                        poignee=dict(parent="vantail", pivot=poignee), bout_loquet=dict(parent="loquet", pivot=bout)),
                animations=dict(ouvrir=_anim(1.8, ("loquet", "rotation", "x", [(0, 0), (0.16, -38), (0.5, -38), (0.66, 0), (1, 0)]),
                                             ("vantail", "rotation", "z", [(0, 0), (0.2, 0), (0.3, 6), (0.37, 7), (0.6, 52), (0.9, 102), (1, 98)])),
                                fermer=_anim(1.6, ("vantail", "rotation", "z", [(0, 98), (0.3, 80), (0.62, 36), (0.82, 0), (0.88, 2.6), (0.94, 0), (1, 0)]),
                                             ("loquet", "rotation", "x", [(0, 0), (0.74, 0), (0.83, -22), (0.95, 0), (1, 0)])),
                                fermer_entrebaillee=_anim(1.0, ("vantail", "rotation", "z", [(0, 22), (0.84, 0), (0.9, 1.2), (1, 0)]),
                                                          ("loquet", "rotation", "x", [(0, 0), (0.72, 0), (0.84, -20), (0.96, 0), (1, 0)]))),
                sons=["loquet_bois", "porte_grince", "porte_claque", "toc_toc"], note="S'ouvre vers +x (dedans).")


def _o(fiche, cap=0, taille=1024, az=-35, detail=(0, -0.25, 0.3), demi=0.18, **kw):
    return dict(fiche=fiche, cap=cap, taille=taille, az=az, detail=detail, demi=demi, **kw)


OBJETS = {
    "chaise": _o(chaise, cap=90, az=55, detail=(0.1, 0, 0.0)),
    "banc": _o(banc, cap=90, az=55, detail=(0, -0.38, 0.2), demi=0.2),
    "table": _o(table, cap=90, taille=2048, az=-55, detail=(-0.3, -0.35, 0.3), demi=0.25),
    "seau": _o(seau, detail=(0, 0, 0.2), demi=0.14, az=-25),
    "caisse": _o(caisse, cap=-90, az=-60, detail=(-0.3, 0.2, 0.2), demi=0.2),
    "tonneau": _o(tonneau, taille=2048, detail=(0, -0.2, 0.3), demi=0.2),
    "lanterne": _o(lanterne, az=-30, detail=(0, -0.1, -0.2), demi=0.12),
    "nasse": _o(nasse, taille=2048, az=-30, detail=(-0.2, 0, 0.0), demi=0.2),
    "pirogue": _o(pirogue, cap=90, taille=2048, az=-40, detail=(0.22, 0, 0.1), demi=0.34),
    "pagaie": _o(pagaie, az=-70, detail=(0, 0, -0.3), demi=0.25),
    "porte": _o(porte, marge_anim=1.1, cap=-90, taille=2048, az=-65, detail=(0, -0.2, 0.0), demi=0.28),
}
