"""Données d'entrée des gestes pour les objets manipulables : points de prise, places, gestes attendus, os mobiles.

Pas de moteur d'animation ici : ces données sont lues ailleurs. Python pur (ni bpy ni mathutils).
Les points se déduisent des cotes du gabarit. Ils sont calculés dans le repère de construction (face à -y),
puis `dans_le_repere_exporte` les passe dans le repère du FBX (quart de tour éventuel) et ajoute les cm d'Unreal.

Repères : Blender en mètres, z en haut, origine = pivot du FBX (au sol). Unreal : cm, (100x, -100y, 100z), à vérifier
au premier import. Rotations en degrés autour des axes Blender. 30 images par seconde.
"""
import math

IPS = 30
PASSES_MIN = 4                                     # règle du projet : une animation n'est faite qu'après 4 passes jugées en mouvement
NON_VUE = "donnees_a_verifier"                     # pistes écrites d'après les cotes, jamais jouées ni regardées
GESTES = ["prendre", "porter", "poser", "utiliser", "ouvrir", "fermer", "pousser", "tirer", "s_asseoir", "s_allonger", "monter", "conduire", "jouer", "boire"]
POSTURES = ["debout", "penche", "accroupi", "assis", "allonge", "marche"]
RANGEMENTS = ["au_sol", "table", "etagere", "mur", "a_la_main", "epaule", "remise", "rue", "quai", "rail", "eau"]
ACTIONS = ["s_asseoir", "s_allonger", "utiliser", "ouvrir", "fermer", "prendre", "pousser", "tirer", "conduire", "monter", "jouer"]
# animations de personnage déjà présentes dans le projet (blender/passants.py, assets/people/moves, unreal/scripts/interactions.py)
ANIMS = ["sit_chair_idle_relaxed_01", "sit_chair_idle_neutral_01", "sit_table_idle_relaxed_01", "sit_table_idle_neutral_01", "drink_drinking", "drink_idle",
         "hold_bag_idle_01", "idle_neutral_01", "walk_slow_01", "cell_phone_talk_01", "M_interaction_bench_idle_loop", "à créer"]
CHAISE, TABLE, BANC, CREER = "sit_chair_idle_relaxed_01", "sit_table_idle_relaxed_01", "M_interaction_bench_idle_loop", "à créer"
# clés que le bloc « interaction » d'une fiche peut fixer : les choix, jamais les points
CLES_FICHE = {"actif": bool, "posture": str, "rangement": str, "animation_personnage": str, "gestes": list, "note": str}


def P(x, y, z):
    return [round(float(x), 3), round(float(y), 3), round(float(z), 3)]


def droite_de(face):
    """Vecteur vers la droite d'un personnage qui regarde dans la direction `face` (x, y)."""
    return (face[1], -face[0])


def deux_mains(centre, face, ecart, z=None):
    """(main droite, main gauche) de part et d'autre de `centre`, pour un personnage tourné vers `face`."""
    rx, ry = droite_de(face)
    x, y = centre[0], centre[1]
    z = centre[2] if z is None else z
    return P(x + rx * ecart, y + ry * ecart, z), P(x - rx * ecart, y - ry * ecart, z)


def place_(nom, action, position, face, anim=CREER, md=None, mg=None, posture=None):
    d = dict(nom=nom, action=action, position=P(*position), regard=P(face[0], face[1], 0.0), animation_personnage=anim, main_droite=md, main_gauche=mg)
    if posture:
        d["posture"] = posture
    return d


def assise(nom, x, y, z, face, anim=CHAISE):
    return place_(nom, "s_asseoir", (x, y, z), face, anim, posture="assis")


def os_(nom, role, pivot, axe, maillage=None, parent="corps", mobile=True):
    return dict(nom=nom, parent=parent, role=role, pivot=P(*pivot), axe=P(*axe), mobile=mobile, maillage=maillage)


def anim(nom, duree, pistes, mains="aucune", boucle=False, evenements=()):
    n = int(round(duree * IPS))
    pp = []
    for os_nom, genre, cles in pistes:
        pp.append({"os": os_nom, genre: [[int(round(t * n)), P(*v)] for t, v in cles]})
    return dict(nom=nom, etat=NON_VUE, passes=0, duree_s=round(n / IPS, 3), images=n, boucle=boucle, pistes=pp, mains_du_personnage=mains,
                evenements=[{"image": int(round(t * n)), "nom": e} for t, e in evenements])


def tourne_os(os_nom, axe, angle, duree=1.0, nom="ouvrir", mains="droite", **kw):
    """Animation simple d'ouverture : de 0 à `angle` degrés autour de l'axe (0, 1 ou 2)."""
    v = [0.0, 0.0, 0.0]
    v[axe] = angle
    return anim(nom, duree, [(os_nom, "rotation_deg", [(0.0, (0, 0, 0)), (1.0, tuple(v))])], mains, **kw)


def roule(os_noms, axe, rayon, vitesse=1.1, nom="rouler", sens=1):
    """Une roue fait un tour complet sur une boucle, à la vitesse de marche."""
    v = [0.0, 0.0, 0.0]
    v[axe] = 360.0 * sens
    m = [c / 2 for c in v]
    return anim(nom, max(0.2, 2 * math.pi * rayon / vitesse), [(o, "rotation_deg", [(0.0, (0, 0, 0)), (0.5, tuple(m)), (1.0, tuple(v))]) for o in os_noms], "aucune", True)


def porte(mains, md=None, mg=None, poignee="", axe=(0, 0, 1), rangement="au_sol", gestes=("prendre", "porter", "poser"), posture="debout", anims=(), anim_perso=CREER):
    return dict(tenue=dict(mains=mains, posture=posture, poignee=poignee, axe_poignee_m=P(*axe), rangement=rangement, main_droite=md, main_gauche=mg,
                           animations_personnage_a_creer=list(anims)), gestes=list(gestes), animation_personnage=anim_perso, usages=[], os=[], animations=[], portable=mains > 0 and "porter" in gestes)


def fixe(gestes, posture="debout", rangement="au_sol", usages=(), os=(), animations=(), anim_perso=CREER, anims=()):
    r = porte(0, rangement=rangement, gestes=gestes, posture=posture, anims=anims, anim_perso=anim_perso)
    r.update(usages=list(usages), os=list(os), animations=list(animations))
    return r


# ------------------------------------------------------------------ par famille (repère de construction)
def meuble(v, lo, hi, g_):
    g, w, p, h = v["genre"], v["largeur"], v["profondeur"], v["hauteur"]
    face = (0, -1)
    if g == "chaise":
        ha = min(0.47, h * 0.52)
        md, mg = deux_mains((0, p / 2 - 0.03, h - 0.05), (0, -1), w / 2 - 0.03)
        r = porte(2, md, mg, "montants du dossier", (0, 0, 1), gestes=("s_asseoir", "prendre", "porter", "poser", "pousser"), anims=("porter_chaise", "tirer_chaise"))
        r["usages"] = [assise("assise_1", 0, 0, ha, face)]
        return r
    if g == "banc":
        n = max(1, int(w / 0.55))
        u = [assise(f"assise_{i + 1}", -w / 2 + (i + 0.5) * w / n, 0, h, face, BANC) for i in range(n)]
        md, mg = deux_mains((0, 0, h - 0.02), face, w / 2 - 0.05)
        r = porte(2, md, mg, "bouts du plateau", (0, 1, 0), gestes=("s_asseoir", "prendre", "porter", "poser")) if w <= 1.8 else fixe(("s_asseoir",))
        r["usages"] = u
        return r
    if g == "table":
        u = [place_("travail", "utiliser", (0, -p / 2 - 0.3, 0), (0, 1), CREER, *deux_mains((0, -p / 2 + 0.15, h), (0, 1), 0.2), posture="debout")]
        u += [assise("a_table", 0, -p / 2 - 0.15, 0.46, (0, 1), TABLE)]
        return fixe(("utiliser", "poser"), usages=u, anims=("travailler_a_table",))
    if g == "lit":
        u = [place_("couche", "s_allonger", (0, 0, 0.56), (0, 1), CREER, posture="allonge"), assise("bord_droit", w / 2 - 0.1, -0.1, 0.56, (1, 0))]
        return fixe(("s_allonger", "s_asseoir"), posture="allonge", usages=u, anims=("se_coucher", "se_lever", "dormir"))
    if g == "etagere":
        z = min(1.0, h * 0.6)
        u = [place_("devant", "prendre", (0, -p / 2 - 0.35, 0), (0, 1), CREER, P(0.1, -p / 2, z), None, posture="debout")]
        return fixe(("prendre", "poser"), rangement="mur", usages=u)
    hc = h * 0.76                                                               # coffre
    md, mg = deux_mains((0, 0, hc * 0.7), (0, 1), w / 2)
    r = porte(2, md, mg, "côtés du coffre", (0, 1, 0), gestes=("ouvrir", "fermer", "prendre", "porter", "poser", "s_asseoir"))
    r["usages"] = [place_("devant", "ouvrir", (0, -p / 2 - 0.4, 0), (0, 1), CREER, *deux_mains((0, -p / 2, hc + 0.02), (0, 1), 0.1), posture="accroupi"),
                   assise("assise_1", 0, 0, h, face)]
    r["os"] = [os_("couvercle", "couvercle", (0, p / 2, hc), (1, 0, 0))]
    r["animations"] = [tourne_os("couvercle", 0, -100.0, 1.0, mains="les_deux")]
    return r


def caisse(v, lo, hi, g_):
    lx, h = v["largeur"], v["hauteur"]
    md, mg = deux_mains((0, 0, h * 0.6), (0, 1), lx / 2)
    return porte(2, md, mg, "flancs de la caisse", (0, 1, 0), gestes=("prendre", "porter", "poser", "pousser"), anims=("porter_caisse",))


def tonneau(v, lo, hi, g_):
    d, h = v["diametre"], v["hauteur"]
    md, mg = deux_mains((0, 0, h * 0.6), (0, 1), d / 2)
    return porte(2, md, mg, "douves, à mi-hauteur", (0, 0, 1), gestes=("prendre", "porter", "poser", "pousser"), anims=("porter_tonneau", "rouler_tonneau"))


def recipient(v, lo, hi, g_):
    g, k = v["genre"], v["echelle"]
    un = lambda p, poi, axe, **kw: porte(1, P(*p), None, poi, axe, rangement="table", **kw)
    two = lambda ec, z, poi, **kw: porte(2, P(ec, 0, z), P(-ec, 0, z), poi, (0, 0, 1), rangement="table", **kw)
    if g == "bouteille":
        return un((0, 0, 0.12 * k), "corps de la bouteille", (0, 0, 1), gestes=("prendre", "porter", "poser", "utiliser", "boire"), anim_perso="drink_drinking")
    if g == "bocal":
        r = un((0.09 * k, 0, 0.12 * k), "flanc du bocal", (0, 0, 1), gestes=("prendre", "porter", "poser", "ouvrir", "fermer"))
        r["os"] = [os_("couvercle", "couvercle", (0, 0, 0.258 * k), (0, 0, 1), "couvercle")]
        r["animations"] = [anim("ouvrir", 1.0, [("couvercle", "rotation_deg", [(0, (0, 0, 0)), (0.6, (0, 0, 200))]), ("couvercle", "translation_m", [(0.6, (0, 0, 0)), (1.0, (0, 0, 0.06))])], "les_deux")]
        return r
    if g == "pot":
        return two(0.19 * k, 0.3 * k, "flancs du pot", gestes=("prendre", "porter", "poser", "utiliser"))
    if g == "jarre":
        return two(0.2 * k, 0.49 * k, "anses", gestes=("prendre", "porter", "poser", "utiliser"))
    if g == "cruche":
        return un((0.16 * k, 0, 0.25 * k), "anse", (0, 0, 1), gestes=("prendre", "porter", "poser", "utiliser"), anims=("verser",))
    if g == "assiettes":
        return two(0.135 * k, 0.03, "bord de la pile", gestes=("prendre", "porter", "poser"))
    if g == "tasse":
        return un((0.066 * k, 0, 0.055 * k), "anse", (0, 0, 1), gestes=("prendre", "porter", "poser", "boire"), anim_perso="drink_drinking")
    if g == "bol":
        return two(0.095 * k, 0.06 * k, "bord du bol", gestes=("prendre", "porter", "poser", "boire"), anim_perso="drink_drinking")
    if g == "marmite":
        r = two(0.19 * k, 0.3 * k, "bord de la marmite", gestes=("prendre", "porter", "poser", "utiliser"))
        return r
    return un((0, 0, 0.39 * k), "anneau de la lanterne", (1, 0, 0), gestes=("prendre", "porter", "poser"), anim_perso="hold_bag_idle_01")


def outil(v, lo, hi, g_):
    g, L = v["genre"], v["longueur"]
    if g in ("pelle", "pioche", "rateau", "houe", "fourche"):
        z = 0.035
        md, mg = P(lo[0] + 0.09, 0, z), P(lo[0] + (hi[0] - lo[0]) * 0.45, 0, z)
        verbe = dict(pelle="pelleter", pioche="piocher", rateau="ratisser", houe="sarcler", fourche="charger_a_la_fourche")[g]
        return porte(2, md, mg, "manche", (1, 0, 0), gestes=("prendre", "porter", "poser", "utiliser"), posture="penche", anims=(verbe,))
    if g == "marteau":
        return porte(1, P(lo[0] + 0.07, 0, 0.025), None, "manche", (1, 0, 0), "table", ("prendre", "porter", "poser", "utiliser"), anims=("marteler",))
    if g == "scie":
        return porte(1, P(lo[0] + 0.08, 0, 0.015), None, "poignée", (0, 1, 0), "table", ("prendre", "porter", "poser", "utiliser"), "penche", ("scier",))
    if g == "enclume":
        u = [place_("forgeron", "utiliser", (0, -0.55, 0), (0, 1), CREER, P(0.15, -0.15, 0.85), P(-0.2, -0.1, 0.75), "debout")]
        return fixe(("utiliser",), usages=u, anims=("forger",))
    if g == "brouette":
        md, mg = deux_mains((-0.9, 0, 0.5), (1, 0), 0.3)
        r = porte(2, md, mg, "bouts des brancards", (1, 0, 0), gestes=("prendre", "pousser", "poser"), posture="marche", anims=("pousser_brouette",), anim_perso="walk_slow_01")
        r["usages"] = [place_("poussee", "pousser", (-1.25, 0, 0), (1, 0), CREER, md, mg, "marche")]
        r["os"] = [os_("roue", "roue", (0.55, 0, 0.2), (0, 1, 0))]
        r["animations"] = [roule(["roue"], 1, 0.2)]
        return r
    if g == "echelle":
        return porte(2, P(0.25, -0.23, 0.035), P(-0.25, -0.23, 0.035), "montant", (1, 0, 0), gestes=("prendre", "porter", "poser", "monter"),
                     anims=("porter_echelle", "grimper_echelle"))
    if g == "baquet":
        r = porte(2, P(0.32, 0, 0.4), P(-0.32, 0, 0.4), "douves hautes", (0, 0, 1), gestes=("prendre", "porter", "poser", "utiliser"), anims=("laver_au_baquet",))
        r["usages"] = [place_("lessive", "utiliser", (0, -0.6, 0), (0, 1), CREER, *deux_mains((0, -0.15, 0.42), (0, 1), 0.12), posture="penche")]
        return r
    r = porte(1, P(0, 0, 0.4), None, "anse", (1, 0, 0), gestes=("prendre", "porter", "poser", "utiliser"), anim_perso="hold_bag_idle_01")     # seau
    r["os"] = [os_("anse", "anse", (0, 0, 0.245), (1, 0, 0))]
    return r


def menage(v, lo, hi, g_, off):
    g = v["genre"]
    Q = lambda x, y, z: P(x + off[0], y + off[1], z + off[2])                  # point du gabarit -> modèle recentré
    T = lambda x, y, z: (x + off[0], y + off[1], z + off[2])

    def devant(y, md=None, mg=None, x=0.0, action="utiliser", posture="debout", face=(0, 1), a=CREER, nom="devant"):
        return place_(nom, action, T(x, y, 0), face, a, md, mg, posture)
    if g in ("chaise", "chaise_bascule", "tabouret"):
        z = dict(chaise=0.47, chaise_bascule=0.44, tabouret=0.49)[g]
        md, mg = (Q(0.19, 0.22, 0.8), Q(-0.19, 0.22, 0.8)) if g != "tabouret" else (Q(0.17, 0, 0.47), Q(-0.17, 0, 0.47))
        md, mg = mg, md                                                        # porteur derrière le dossier, tourné vers -y : sa droite est en -x
        r = porte(2, md, mg, "dossier" if g != "tabouret" else "assise", (0, 0, 1), gestes=("s_asseoir", "prendre", "porter", "poser"), anims=("porter_chaise",))
        r["usages"] = [place_("assise_1", "s_asseoir", T(0, 0, z), (0, -1), CHAISE, posture="assis")]
        if g == "chaise_bascule":
            r["os"] = [os_("bascule", "bascule", T(0, 0, 0.93), (1, 0, 0), None)]
            r["animations"] = [anim("se_balancer", 2.4, [("bascule", "rotation_deg", [(0, (0, 0, 0)), (0.25, (6, 0, 0)), (0.5, (0, 0, 0)), (0.75, (-6, 0, 0)), (1, (0, 0, 0))])], "aucune", True)]
        return r
    if g in ("toupie", "cerceau", "cheval_bascule", "cubes", "train_bois", "cerf_volant"):
        g4 = ("prendre", "porter", "poser", "jouer")
        if g == "cheval_bascule":
            r = porte(2, Q(-0.2, -0.1, 0.45), Q(0.2, -0.1, 0.45), "corps du cheval", (1, 0, 0), "au_sol", g4)
            r["os"] = [os_("bascule", "bascule", T(0, 0, 1.18), (0, 1, 0))]
            r["animations"] = [anim("se_balancer", 1.8, [("bascule", "rotation_deg", [(0, (0, 0, 0)), (0.25, (0, 9, 0)), (0.5, (0, 0, 0)), (0.75, (0, -9, 0)), (1, (0, 0, 0))])], "aucune", True)]
            return r
        pos, poi = dict(toupie=((0, 0, 0.03), "corps de la toupie"), cerceau=((0.26, -0.015, 0.56), "baguette"), cubes=((0, 0, 0.2), "cube du haut"),
                        train_bois=((0.02, 0, 0.1), "wagon"), cerf_volant=((0, 0.12, 0.02), "croisillon"))[g]
        return porte(1, Q(*pos), None, poi, (0, 0, 1), "au_sol", g4)
    if g == "lit":
        u = [place_("couche", "s_allonger", T(0, 0, 0.58), (0, 1), CREER, posture="allonge"), place_("bord_droit", "s_asseoir", T(0.55, -0.1, 0.57), (1, 0), CHAISE, posture="assis"),
             place_("bord_gauche", "s_asseoir", T(-0.55, -0.1, 0.57), (-1, 0), CHAISE, posture="assis")]
        return fixe(("s_allonger", "s_asseoir"), posture="allonge", usages=u, anims=("se_coucher", "se_lever", "dormir"))
    if g == "poele":
        r = fixe(("utiliser", "ouvrir", "fermer"), usages=[devant(-0.75, Q(0.2, -0.2, 0.82), Q(-0.2, -0.2, 0.82))], anims=("cuisiner", "enfourner"),
                 os=[os_("porte_four", "porte", T(-0.08, -0.325, 0.48), (0, 0, 1))], animations=[tourne_os("porte_four", 2, -100.0)])
        return r
    if g == "glaciere":
        u = [devant(-0.75, Q(-0.07, -0.32, 0.51), None, action="ouvrir")]
        o = [os_("porte_gauche", "porte", T(-0.33, -0.285, 0.51), (0, 0, 1)), os_("porte_droite", "porte", T(0.01, -0.285, 0.51), (0, 0, 1)),
             os_("porte_glace", "porte", T(-0.33, -0.285, 1.01), (0, 0, 1))]
        return fixe(("ouvrir", "fermer", "prendre", "poser"), usages=u, os=o, animations=[tourne_os(x["nom"], 2, -100.0, nom="ouvrir_" + x["nom"]) for x in o])
    if g == "pompe":
        md, mg = Q(-0.03, 0.52, 0.81), Q(0.03, 0.52, 0.81)
        u = [place_("pompage", "utiliser", T(0, 0.95, 0), (0, -1), CREER, md, mg, "debout")]
        return fixe(("utiliser",), usages=u, os=[os_("levier", "levier", T(0, 0.05, 1.06), (1, 0, 0))], anims=("pomper",),
                    animations=[anim("pomper", 1.2, [("levier", "rotation_deg", [(0, (0, 0, 0)), (0.5, (24, 0, 0)), (1, (0, 0, 0))])], "les_deux", True, [(0.5, "eau")])])
    if g in ("panier", "valise"):
        z, axe = (0.47, (1, 0, 0)) if g == "panier" else (0.465, (1, 0, 0))
        return porte(1, Q(0, 0, z), None, "anse" if g == "panier" else "poignée", axe, anim_perso="hold_bag_idle_01")
    if g == "malle":
        r = porte(2, Q(0.525, 0, 0.3), Q(-0.525, 0, 0.3), "poignées latérales", (0, 1, 0), gestes=("ouvrir", "fermer", "prendre", "porter", "poser", "s_asseoir"), anims=("porter_malle",))
        r["usages"] = [devant(-0.7, Q(0.1, -0.27, 0.4), Q(-0.1, -0.27, 0.4), action="ouvrir", posture="accroupi"), place_("assise_1", "s_asseoir", T(0, 0, 0.55), (0, -1), CHAISE, posture="assis")]
        r["os"] = [os_("couvercle", "couvercle", T(0, 0.26, 0.385), (1, 0, 0))]
        r["animations"] = [tourne_os("couvercle", 0, -100.0, mains="les_deux")]
        return r
    if g == "bidon_lait":
        r = porte(2, Q(0.175, 0, 0.52), Q(-0.175, 0, 0.52), "anses", (0, 0, 1), anims=("porter_bidon",))
        return r
    if g == "baratte":
        md, mg = Q(0.01, 0, 1.0), Q(0.01, 0, 0.9)
        r = porte(2, Q(0.17, 0, 0.45), Q(-0.17, 0, 0.45), "douves", (0, 0, 1), gestes=("prendre", "porter", "poser", "utiliser"), anims=("baratter",))
        r["usages"] = [devant(-0.45, md, mg)]
        r["os"] = [os_("baton", "piston", T(0, 0, 0.6), (0, 0, 1))]
        r["animations"] = [anim("baratter", 1.0, [("baton", "translation_m", [(0, (0, 0, 0)), (0.5, (0, 0, -0.18)), (1, (0, 0, 0))])], "les_deux", True)]
        return r
    if g == "balai":
        return porte(2, Q(0, 0, 1.0), Q(0, 0, 1.35), "manche", (0, 0, 1), "mur", ("prendre", "porter", "poser", "utiliser"), "penche", ("balayer",))
    if g == "cafetiere":
        return porte(1, Q(-0.128, 0, 0.15), None, "anse", (0, 0, 1), "table", ("prendre", "porter", "poser", "utiliser"), anims=("verser",))
    if g == "bouilloire":
        return porte(1, Q(0, 0, 0.246), None, "poignée", (1, 0, 0), "table", ("prendre", "porter", "poser", "utiliser"), anims=("verser",))
    if g == "poele_a_frire":
        return porte(1, Q(0.32, 0, 0.047), None, "manche", (1, 0, 0), "table", ("prendre", "porter", "poser", "utiliser"), anims=("cuisiner",))
    if g == "lampe":
        return porte(1, Q(0, 0, 0.07), None, "pied", (0, 0, 1), "table", ("prendre", "porter", "poser", "utiliser"))
    if g == "horloge":
        r = porte(2, Q(0.168, 0, 0.15), Q(-0.168, 0, 0.15), "côtés", (0, 0, 1), "etagere", ("prendre", "porter", "poser", "utiliser"))
        r["usages"] = [devant(-0.45, Q(0, -0.09, 0.175), None)]
        return r
    if g == "telephone":
        r = fixe(("utiliser",), rangement="mur", anims=("telephoner_au_mur",), anim_perso="cell_phone_talk_01",
                 usages=[devant(-0.55, Q(0.17, -0.06, 0.4), Q(-0.16, -0.06, 0.4))],
                 os=[os_("combine", "combine", T(-0.16, -0.06, 0.45), (0, 0, 1)), os_("manivelle", "manivelle", T(0.135, -0.06, 0.4), (1, 0, 0))],
                 animations=[anim("sonner_le_central", 1.5, [("manivelle", "rotation_deg", [(0, (0, 0, 0)), (0.5, (540, 0, 0)), (1, (1080, 0, 0))])], "droite", evenements=[(0.1, "sonnerie")])])
        r["note"] = "poste mural : poser le bas de la planchette à 1,00 m du sol"
        return r
    if g == "phonographe":
        r = porte(2, Q(0.22, 0, 0.06), Q(-0.22, 0, 0.06), "coffret", (0, 1, 0), "table", ("prendre", "porter", "poser", "utiliser"), anims=("remonter_phonographe",))
        r["usages"] = [devant(-0.5, Q(0.31, -0.05, 0.05), None)]
        r["os"] = [os_("manivelle", "manivelle", T(0.24, -0.05, 0.1), (1, 0, 0)), os_("plateau", "plateau", T(-0.02, 0, 0.205), (0, 0, 1))]
        r["animations"] = [roule(["manivelle"], 0, 0.175, nom="remonter"), anim("jouer_disque", 0.767, [("plateau", "rotation_deg", [(0, (0, 0, 0)), (0.5, (0, 0, -180)), (1, (0, 0, -360))])], "aucune", True)]
        return r
    if g == "radio":
        r = porte(2, Q(0.2, 0, 0.1), Q(-0.3, 0, 0.1), "coffret", (0, 1, 0), "table", ("prendre", "porter", "poser", "utiliser"))
        r["usages"] = [devant(-0.55, Q(0.07, -0.13, 0.135), Q(-0.21, -0.13, 0.135), x=-0.06, a=TABLE, posture="assis", action="utiliser")]
        return r
    if g == "machine_a_coudre":
        u = [place_("couture", "s_asseoir", T(0, -0.55, 0.46), (0, 1), TABLE, Q(0.12, -0.1, 0.75), Q(-0.18, -0.1, 0.75), "assis")]
        o = [os_("pedale", "pedale", T(0, 0, 0.099), (1, 0, 0)), os_("roue", "roue", T(0.3, 0, 0.3), (1, 0, 0)), os_("volant", "roue", T(0.205, 0, 0.9), (1, 0, 0))]
        a = [anim("coudre", 0.5, [("pedale", "rotation_deg", [(0, (10, 0, 0)), (0.5, (-10, 0, 0)), (1, (10, 0, 0))]), ("roue", "rotation_deg", [(0, (0, 0, 0)), (0.5, (180, 0, 0)), (1, (360, 0, 0))]),
                                ("volant", "rotation_deg", [(0, (0, 0, 0)), (0.5, (540, 0, 0)), (1, (1080, 0, 0))])], "les_deux", True)]
        return fixe(("s_asseoir", "utiliser"), posture="assis", usages=u, os=o, animations=a, anims=("coudre_a_la_machine",))
    if g == "machine_a_ecrire":
        r = porte(2, Q(0.2, 0, 0.07), Q(-0.2, 0, 0.07), "flancs", (0, 1, 0), "table", ("prendre", "porter", "poser", "utiliser"), anims=("taper_a_la_machine",))
        r["usages"] = [place_("frappe", "utiliser", T(0, -0.5, 0), (0, 1), TABLE, Q(0.09, -0.11, 0.12), Q(-0.09, -0.11, 0.12), "assis")]
        return r
    if g == "caisse_enregistreuse":
        return fixe(("utiliser",), rangement="table", anims=("encaisser",), usages=[devant(-0.6, Q(0.05, -0.09, 0.33), Q(-0.1, -0.09, 0.3))],
                    os=[os_("manivelle", "manivelle", T(0.215, 0, 0.28), (1, 0, 0))], animations=[roule(["manivelle"], 0, 0.14, nom="encaisser")])
    if g == "balance":
        r = porte(2, Q(0.22, 0, 0.03), Q(-0.22, 0, 0.03), "socle", (0, 1, 0), "table", ("prendre", "porter", "poser", "utiliser"))
        r["usages"] = [devant(-0.45, Q(0.2, 0, 0.19), Q(-0.2, 0, 0.19))]
        return r
    if g == "piano":
        u = [place_("jeu", "jouer", T(0, -0.62, 0.49), (0, 1), CREER, Q(0.22, -0.22, 0.7), Q(-0.22, -0.22, 0.7), "assis")]
        return fixe(("s_asseoir", "jouer"), posture="assis", usages=u, anims=("jouer_du_piano",))
    return None


def rue(v, lo, hi, g_, off):
    g = v["genre"]
    Q = lambda x, y, z: P(x + off[0], y + off[1], z + off[2])
    T = lambda x, y, z: (x + off[0], y + off[1], z + off[2])
    if g == "boite_aux_lettres":
        return fixe(("ouvrir", "fermer", "prendre", "poser"), rangement="rue", usages=[place_("courrier", "ouvrir", T(0, -0.75, 0), (0, 1), CREER, Q(0, -0.3, 1.27), None, "debout")],
                    os=[os_("porte", "porte", T(0, -0.278, 1.081), (1, 0, 0)), os_("drapeau", "drapeau", T(0.118, 0.06, 1.2), (1, 0, 0))],
                    animations=[tourne_os("porte", 0, 110.0, 0.7), tourne_os("drapeau", 0, 90.0, 0.5, nom="baisser_drapeau")])
    if g == "barre_attache":
        md, mg = deux_mains(T(1.15, -0.1, 0.8), (0, 1), 0.08)
        return fixe(("utiliser",), rangement="rue", usages=[place_("attacher", "utiliser", T(1.15, -0.55, 0), (0, 1), CREER, md, mg, "debout")], anims=("attacher_un_cheval",))
    if g == "banc_public":
        u = [place_(f"assise_{i + 1}", "s_asseoir", T(x, -0.03, 0.46), (0, -1), BANC, posture="assis") for i, x in enumerate((-0.55, 0.0, 0.55))]
        return fixe(("s_asseoir",), "assis", "rue", u, anim_perso=BANC)
    if g == "pompe_essence":
        return fixe(("utiliser", "prendre", "poser"), rangement="rue", usages=[place_("servir", "utiliser", T(0.2, -0.75, 0), (0, 1), CREER, Q(0.15, -0.23, 1.1), None, "debout")],
                    os=[os_("pistolet", "tuyau", T(0.2, -0.16, 1.0), (0, 0, 1))], anims=("faire_le_plein",))
    if g == "fut_metal":
        md, mg = deux_mains(T(0, 0, 0.7), (0, 1), 0.3)
        return porte(2, md, mg, "bord du fût", (0, 0, 1), "quai", ("prendre", "porter", "poser", "pousser"), anims=("rouler_fut",))
    if g == "bicyclette":
        md, mg = Q(-0.23, 0.245, 0.98), Q(-0.23, -0.245, 0.98)
        r = porte(2, md, mg, "poignées du guidon", (0, 1, 0), "rue", ("conduire", "pousser", "prendre", "poser"), "assis", ("pedaler", "monter_a_velo"))
        r["usages"] = [place_("selle", "conduire", T(0.2, 0, 0.955), (-1, 0), CREER, md, mg, "assis")]
        r["os"] = [os_("roue_avant", "roue", T(-0.56, 0, 0.35), (0, 1, 0)), os_("roue_arriere", "roue", T(0.56, 0, 0.35), (0, 1, 0)),
                   os_("guidon", "guidon", T(-0.34, 0, 0.95), (0, 0, 1)), os_("pedalier", "pedalier", T(0.08, 0, 0.31), (0, 1, 0))]
        r["animations"] = [roule(["roue_avant", "roue_arriere"], 1, 0.35, 3.0, sens=-1), roule(["pedalier"], 1, 0.45, 3.0, "pedaler", -1)]
        return r
    if g == "nasse":
        return porte(2, Q(0.32, 0, 0.4), Q(-0.32, 0, 0.4), "arêtes du casier", (0, 1, 0), "quai")
    if g == "cloche":
        md, mg = Q(0.38, -0.06, 0.91), Q(0.28, -0.04, 0.93)
        return fixe(("utiliser", "tirer"), usages=[place_("corde", "tirer", T(0.4, -0.5, 0), (0, 1), CREER, md, mg, "debout")], os=[os_("cloche", "cloche", T(0, 0, 1.93), (0, 1, 0))],
                    anims=("sonner_la_cloche",), animations=[anim("sonner", 1.6, [("cloche", "rotation_deg", [(0, (0, 0, 0)), (0.25, (0, 30, 0)), (0.75, (0, -30, 0)), (1, (0, 0, 0))])], "les_deux", True, [(0.25, "cloche"), (0.75, "cloche")])])
    if g == "ruche":
        md, mg = deux_mains(T(0, 0, 0.93), (0, 1), 0.29)
        return fixe(("ouvrir", "fermer"), usages=[place_("apiculteur", "ouvrir", T(0, -0.6, 0), (0, 1), CREER, md, mg, "penche")], os=[os_("couvercle", "couvercle", T(0, 0, 0.93), (0, 0, 1))],
                    animations=[anim("ouvrir", 1.2, [("couvercle", "translation_m", [(0, (0, 0, 0)), (1, (0, 0, 0.18))])], "les_deux")])
    if g == "botte_foin":
        return porte(2, Q(0.286, 0, 0.43), Q(-0.286, 0, 0.43), "ficelles", (0, 1, 0), "remise", anims=("porter_botte",))
    if g == "charrue":
        md, mg = Q(-1.1, -0.25, 0.855), Q(-1.1, 0.25, 0.855)
        r = porte(2, md, mg, "mancherons", (1, 0, 0), "remise", ("pousser",), "marche", ("labourer",), "walk_slow_01")
        r["usages"] = [place_("laboureur", "pousser", T(-1.45, 0, 0), (1, 0), CREER, md, mg, "marche")]
        r["os"] = [os_("roue", "roue", T(0.95, 0, 0.13), (0, 1, 0))]
        r["animations"] = [roule(["roue"], 1, 0.13)]
        return r
    if g == "etal":
        md, mg = deux_mains(T(0, 0.35, 0.87), (0, -1), 0.3)
        return fixe(("utiliser", "prendre", "poser"), rangement="rue", usages=[place_("marchand", "utiliser", T(0, 0.75, 0), (0, -1), CREER, md, mg, "debout"),
                                                                              place_("client", "prendre", T(0, -0.8, 0), (0, 1), CREER, None, None, "debout")])
    if g == "charrette_a_bras":
        md, mg = deux_mains(T(0, -1.25, 0.58), (0, -1), 0.28)
        r = porte(2, md, mg, "traverse des brancards", (1, 0, 0), "rue", ("tirer", "pousser", "poser"), "marche", ("tirer_charrette",), "walk_slow_01")
        r["usages"] = [place_("tireur", "tirer", T(0, -1.55, 0), (0, -1), CREER, md, mg, "marche"), place_("chargement", "poser", T(0, 1.15, 0), (0, -1), CREER, None, None, "debout")]
        r["os"] = [os_("roue_gauche", "roue", T(0.5, 0, 0.45), (1, 0, 0)), os_("roue_droite", "roue", T(-0.5, 0, 0.45), (1, 0, 0))]
        r["animations"] = [roule(["roue_gauche", "roue_droite"], 0, 0.45)]
        return r
    return None


def puits(v, lo, hi, g_):
    if not (v["potence"] or v["toit"] != "aucun"):
        return None
    R, H, zt = v["diametre"] / 2, v["hauteur_margelle"], 1.62
    md = P(R + 0.33, 0, zt - 0.25)
    u = [place_("manivelle", "utiliser", (R + 0.34, -0.55, 0), (0, 1), CREER, md, None, "penche")]
    o = [os_("treuil", "manivelle", (0, 0, zt), (1, 0, 0))]
    pistes = [("treuil", "rotation_deg", [(0, (0, 0, 0)), (0.5, (720, 0, 0)), (1, (1440, 0, 0))])]
    if v["seau"]:
        o.append(os_("seau", "seau", (0, -0.08, H), (0, 0, 1)))
        pistes.append(("seau", "translation_m", [(0, (0, 0, -0.8)), (1, (0, 0, 0))]))
    return fixe(("utiliser", "prendre"), usages=u, os=o, animations=[anim("remonter_le_seau", 4.0, pistes, "droite", evenements=[(0.95, "eau")])], anims=("tourner_la_manivelle",))


def barque(v, lo, hi, g_):
    L, W, C = v["longueur"], v["largeur"], v["creux"]
    n = max(1, v["bancs"])
    u = []
    for k in range(n):
        y = -L / 2 + L * (k + 1) / (n + 1)
        md, mg = deux_mains((0, y + 0.25, C + 0.12), (0, 1), min(0.3, W * 0.32))
        u.append(place_(f"banc_{k + 1}", "conduire" if k == 0 else "s_asseoir", (0, y, C * 0.66), (0, 1), CHAISE if k else CREER, md if k == 0 else None, mg if k == 0 else None, "assis"))
    r = fixe(("s_asseoir", "conduire", "pousser"), "assis", "eau", u, anims=("ramer" if v["rames"] else "pagayer", "monter_en_barque"))
    if v["rames"]:
        r["os"] = [os_("rame_droite", "rame", (-W / 2, 0, C + 0.05), (0, 0, 1)), os_("rame_gauche", "rame", (W / 2, 0, C + 0.05), (0, 0, 1))]
        r["animations"] = [anim("ramer", 2.0, [("rame_droite", "rotation_deg", [(0, (0, 0, 25)), (0.5, (0, 0, -25)), (1, (0, 0, 25))]),
                                               ("rame_gauche", "rotation_deg", [(0, (0, 0, -25)), (0.5, (0, 0, 25)), (1, (0, 0, -25))])], "les_deux", True, [(0.1, "eau")])]
    return r


def charrette(v, lo, hi, g_):
    L, W, hr, r_ = v["longueur_caisse"], v["largeur_caisse"], v["hauteur_ridelles"], v["rayon_roue"]
    deux = v["genre"] == "tombereau"
    z = r_ + 0.1
    br = 1.7 if v["brancards"] else 0.0
    dy = br / 2
    zb = z + 0.02 + hr
    md, mg = deux_mains((0, -L / 2 + dy + 0.02, zb + 0.28), (0, -1), 0.12)
    u = [place_("meneur", "conduire", (0, -L / 2 + dy + 0.22, zb), (0, -1), CHAISE, md, mg, "assis"),
         place_("chargement", "poser", (0, L / 2 + dy + 0.5, 0), (0, -1), CREER, None, None, "debout"),
         place_("a_la_bride", "tirer", (W / 2 + 0.5, -L / 2 + dy - br - 0.2, 0), (0, -1), "walk_slow_01", None, None, "marche")]
    roues = [(0.1, r_)] if deux else [(L / 2 - r_ * 0.75, r_), (-L / 2 + r_ * 0.6, r_ * 0.78)]
    o, a = [], []
    for k, (y, rr) in enumerate(roues):
        noms = []
        for sx, c in ((1, "gauche"), (-1, "droite")):
            nom = f"roue_{'av' if (not deux and k == 1) else 'ar'}_{c}"
            o.append(os_(nom, "roue", (sx * (W / 2 + 0.13), y + dy, rr), (1, 0, 0)))
            noms.append(nom)
        a.append(roule(noms, 0, rr, nom="rouler" if k == 0 else "rouler_avant"))
    g_ = ["conduire", "s_asseoir", "poser", "prendre"]
    if v["brancards"] and deux:
        u.append(place_("aux_brancards", "pousser", (0, -L / 2 + dy - br - 0.25, 0), (0, 1), CREER, *deux_mains((0, -L / 2 + dy - br + 0.08, z - 0.06), (0, 1), 0.36), posture="marche"))
        g_.append("pousser")
    return fixe(g_, "assis", "remise", u, o, a, anims=("mener_attelage", "charger_charrette"))


def vehicule(v, lo, hi, g_):
    g = v["genre"]
    al = v["allonge"] if g == "camionnette" else 0.0
    dy = -al / 2 - (0.04 if g == "camionnette" else 0.0)
    r_, ya, yb, W = 0.39, -1.28, 1.24 + al, 0.56
    y0 = -0.56
    y1 = {"camionnette": 0.42, "berline": 1.38, "torpedo": 1.38}[g]
    bancs = [0.42] if g == "camionnette" else [0.42, y1 - 0.03]
    md, mg = P(0.1, y0 + 0.42 + dy, 1.38), P(0.44, y0 + 0.42 + dy, 1.38)
    u = [place_("conducteur", "conduire", (0.27, bancs[0] - 0.27 + dy, 0.87), (0, -1), CREER, md, mg, "assis"),
         assise("passager_avant", -0.27, bancs[0] - 0.27 + dy, 0.87, (0, -1))]
    if len(bancs) > 1:
        u += [assise("passager_arriere_gauche", 0.27, bancs[1] - 0.27 + dy, 0.87, (0, -1)), assise("passager_arriere_droit", -0.27, bancs[1] - 0.27 + dy, 0.87, (0, -1))]
    portes = [(y0 + 0.14, y0 + 0.86)] if g == "camionnette" else [(y0 + 0.13, y0 + 0.86), (y0 + 0.97, y0 + 1.70)]
    o, a = [], []
    for sg, c in ((1, "gauche"), (-1, "droite")):
        for k, (pa, pb) in enumerate(portes):
            nom = f"porte_{'av' if k == 0 else 'ar'}_{c}"
            grp = f"porte{sg}_{k}"
            o.append(os_(nom, "porte", (sg * (W + 0.002), pa + dy, 0.95), (0, 0, 1), grp if grp in g_ else None))
            a.append(tourne_os(nom, 2, -sg * 70.0, 0.9, nom="ouvrir_" + nom, mains="gauche" if sg < 0 else "droite"))
            u.append(place_(f"ouvrir_{nom}", "ouvrir", (sg * 1.15, pb + dy, 0), (-sg, 0), CREER, P(sg * (W + 0.03), pb - 0.1 + dy, 1.15), None, "debout"))
    noms = []
    for y, av in ((ya, "av"), (yb, "ar")):
        for sx, c in ((1, "gauche"), (-1, "droite")):
            grp = f"roue{round(sx * 0.71, 2)}_{round(y, 2)}"
            o.append(os_(f"roue_{av}_{c}", "roue", (sx * 0.71, y + dy, r_ - 0.005), (1, 0, 0), grp if grp in g_ else None))
            noms.append(f"roue_{av}_{c}")
    o.append(os_("volant", "volant", (0.27, y0 + 0.40 + dy, 1.33), (0, -0.62, 0.79), "volant" if "volant" in g_ else None))
    a.append(roule(noms, 0, r_, 4.0))
    if g == "camionnette":
        u.append(place_("chargement", "poser", (0, 1.74 + al + dy + 0.55, 0), (0, -1), CREER, None, None, "debout"))
    return fixe(("conduire", "s_asseoir", "ouvrir", "fermer"), "assis", "rue", u, o, a, anims=("conduire_automobile", "monter_en_voiture"))


def bateau(v, lo, hi, g_):
    g, L, W = v["genre"], v["longueur"], v["largeur"]
    if g == "bac":
        C, Lc = 0.85, L - 2.6
        xa = -W / 2 + 0.95
        if v["traction"] == "cable":
            md, mg = deux_mains((xa + 0.5, 0, C + 0.6), (-1, 0), 0.24)
            u = [place_("passeur", "utiliser", (xa + 0.95, 0, C), (-1, 0), CREER, md, mg, "debout")]
            o = [os_("treuil", "roue", (xa + 0.48, 0, C + 0.55), (1, 0, 0))]
            a = [roule(["treuil"], 0, 0.34, 1.0, "haler")]
            anims = ("tourner_le_treuil",)
        else:
            md, mg = P(W / 2 - 0.55, -Lc * 0.3, C + 1.1), P(W / 2 - 0.55, -Lc * 0.3 - 0.3, C + 0.8)
            u = [place_("passeur", "utiliser", (W / 2 - 0.85, -Lc * 0.3, C), (0, 1), CREER, md, mg, "penche")]
            o, a, anims = [], [], ("pousser_a_la_perche",)
        u.append(place_("embarquement", "monter", (0, -Lc / 2 + 0.3, C), (0, 1), CREER))
        return fixe(("utiliser", "conduire", "monter"), "debout", "eau", u, o, a, anims=anims)
    if g == "vapeur":
        rr = min(1.9, W * 0.3)
        C, Lc = 1.15, L - rr * 2 - 0.2
        zu = C + 2.45
        yp = -Lc * 0.14 + 0.9 - rr
        md, mg = deux_mains((0, yp - 0.55, zu + 1.2), (0, -1), 0.2)
        u = [place_("pilote", "conduire", (0, yp - 0.15, zu + 0.08), (0, -1), CREER, md, mg, "debout"),
             place_("embarquement", "monter", (0, -Lc / 2 + 1.0 - rr, C), (0, 1), CREER)]
        return fixe(("conduire", "monter"), "debout", "eau", u, anims=("tenir_la_barre",))
    return None


def wagon(v, lo, hi, g_):
    if v["genre"] not in ("couvert", "betail"):
        return None
    zp, porte_ = 1.0 + 0.24 + 0.07 + 0.045, 1.1
    o, a, u = [], [], []
    for sy, c in ((-1, "a"), (1, "b")):
        y = sy * 1.53
        o.append(os_(f"porte_{c}", "porte_coulissante", (0, y, zp + 1.1), (1, 0, 0)))
        a.append(anim(f"ouvrir_porte_{c}", 2.0, [(f"porte_{c}", "translation_m", [(0, (0, 0, 0)), (1, (2.0, 0, 0))])], "les_deux", evenements=[(0.05, "grincement"), (0.95, "butee")]))
        u.append(place_(f"ouvrir_{c}", "ouvrir", (-porte_ - 0.2, sy * 2.05, 0), (0, -sy), CREER, P(-porte_ + 0.15, sy * 1.57, zp + 0.3), None, "debout"))
        u.append(place_(f"charger_{c}", "poser", (0, sy * 2.2, 0), (0, -sy), CREER, None, None, "debout"))
    r = fixe(("ouvrir", "fermer", "poser", "prendre"), "debout", "rail", u, o, a, anims=("faire_coulisser_la_porte",))
    r["note"] = "origine sur le dessus du rail : le sol est environ 0,3 m plus bas"
    return r


def tramway(v, lo, hi, g_):
    L = v["longueur"]
    hy, W, z0 = L / 2, 1.24, 0.85 + 0.045
    ya, yb = -hy + 1.05, hy - 1.05
    n = int((yb - ya) / 0.78)
    pas = (yb - ya) / n
    md, mg = deux_mains((0, -hy + 0.45, z0 + 1.05), (0, -1), 0.2)
    u = [place_("conducteur", "conduire", (0, -hy + 0.75, z0), (0, -1), CREER, md, mg, "debout")]
    k = 0
    for i in range(1, n):
        for sx in (-1, 1):
            k += 1
            u.append(assise(f"passager_{k}", sx * 0.74, ya + i * pas - 0.02, z0 + 0.45, (0, -1)))
    o, a = [], []
    for sy, c in ((-1, "av"), (1, "ar")):
        for sx, d in ((1, "gauche"), (-1, "droite")):
            nom = f"portiere_{c}_{d}"
            o.append(os_(nom, "porte", (sx * W, sy * (hy - 1.0), z0 + 0.9), (0, 0, 1), f"portiere_{c}" if f"portiere_{c}" in g_ else None))
            a.append(tourne_os(nom, 2, -sx * sy * 75.0, 1.0, nom="ouvrir_" + nom))
    r = fixe(("conduire", "s_asseoir", "monter", "ouvrir", "fermer"), "assis", "rail", u, o, a, anims=("conduire_tramway", "monter_en_tramway"))
    r["note"] = "origine sur le dessus du rail"
    return r


def caleche(v, lo, hi, g_):
    z = 0.84
    md, mg = deux_mains((0, 0.0, z + 0.62), (0, -1), 0.1)
    u = [place_("meneur", "conduire", (0.22, 0.72, z + 0.52), (0, -1), CHAISE, md, mg, "assis"), assise("passager", -0.22, 0.72, z + 0.52, (0, -1)),
         place_("montee", "monter", (1.1, 0.09, 0), (-1, 0), CREER, P(0.55, 0.3, z + 0.4), None, "debout")]
    o, a = [], []
    for y, rr, c in ((-0.45, 0.5, "av"), (0.85, 0.62, "ar")):
        noms = []
        for sx, d in ((1, "gauche"), (-1, "droite")):
            grp = f"roue_{c}{'g' if sx < 0 else 'd'}"
            o.append(os_(f"roue_{c}_{d}", "roue", (sx * 0.68, y, rr), (1, 0, 0), grp if grp in g_ else None))
            noms.append(f"roue_{c}_{d}")
        a.append(roule(noms, 0, rr, 2.5, f"rouler_{c}"))
    return fixe(("conduire", "s_asseoir", "monter"), "assis", "remise", u, o, a, anims=("mener_attelage",))


def foyer(v, lo, hi, g_):
    g = v["genre"]
    if g == "four":
        u = [place_("enfourner", "utiliser", (0, lo[1] - 0.6, 0), (0, 1), CREER, P(0.15, lo[1], 1.0), P(-0.15, lo[1], 1.0), "penche")]
        return fixe(("utiliser", "ouvrir"), usages=u, anims=("enfourner",))
    r_, anim_, pos = (1.05, CREER, "accroupi") if g == "feu_de_camp" else (0.65, "idle_neutral_01", "debout")
    u = []
    for i in range(3 if g == "feu_de_camp" else 2):
        a = -math.pi / 2 + i * 2 * math.pi / (3 if g == "feu_de_camp" else 2)
        p = (r_ * math.cos(a), r_ * math.sin(a), 0)
        face = (-math.cos(a), -math.sin(a))
        md, mg = deux_mains((p[0] + face[0] * 0.35, p[1] + face[1] * 0.35, 0.55 if g == "feu_de_camp" else 1.05), face, 0.15)
        u.append(place_(f"chauffe_{i + 1}", "utiliser", p, face, anim_, md, mg, pos))
    return fixe(("utiliser",), pos, usages=u, anims=("se_chauffer",))


def tas(v, lo, hi, g_):
    g = v["genre"]
    if g not in ("bois", "planches", "charbon", "sacs", "coton", "bananes", "paille"):
        return None
    y = lo[1]
    z = max(0.25, min(1.0, hi[2] * 0.7))
    md, mg = deux_mains((0, y + 0.12, z), (0, 1), 0.2)
    u = [place_("prise", "prendre", (0, y - 0.4, 0), (0, 1), CREER, md, mg, "penche")]
    return fixe(("prendre", "poser"), "penche", usages=u, anims=("charger_sur_l_epaule" if g in ("sacs", "coton", "bananes") else "ramasser",))


def sechoir(v, lo, hi, g_):
    L, H = v["longueur"], v["hauteur"]
    n = max(1, int(round(L / 2.2)))
    u = []
    for i in range(n):
        x = -L / 2 + (i + 0.5) * L / n
        md, mg = deux_mains((x, -0.05, H - 0.1), (0, 1), 0.25)
        u.append(place_(f"travee_{i + 1}", "utiliser", (x, -0.55, 0), (0, 1), CREER, md, mg, "debout"))
    return fixe(("utiliser", "prendre", "poser"), usages=u, anims=("etendre_le_linge" if v["genre"] == "linge" else "ramender_le_filet",))


FAMILLES = dict(meuble=meuble, caisse=caisse, tonneau=tonneau, recipient=recipient, outil=outil, puits=puits, barque=barque, charrette=charrette,
                vehicule=vehicule, bateau=bateau, wagon=wagon, tramway=tramway, caleche=caleche, foyer=foyer, tas=tas, sechoir=sechoir)
RECENTREES = dict(menage=menage, rue=rue)          # leurs points se corrigent du recentrage fait par le gabarit


def calcule(famille, v, lo, hi, groupes=(), decalage=(0, 0, 0)):
    """Données de gestes d'un modèle dans le repère de construction, ou None s'il n'est pas manipulable."""
    if famille in RECENTREES:
        return RECENTREES[famille](v, lo, hi, set(groupes), decalage)
    f = FAMILLES.get(famille)
    return f(v, lo, hi, set(groupes)) if f else None


# ------------------------------------------------------------------ repère du FBX et cm d'Unreal
def cm(p):
    return [round(100 * p[0], 1) + 0.0, round(-100 * p[1], 1) + 0.0, round(100 * p[2], 1) + 0.0]


def _tourne(p, quart):
    return P(-p[1] + 0.0, p[0] + 0.0, p[2]) if quart else p


def _point(p, quart):
    if p is None:
        return None
    q = _tourne(p, quart)
    return {"m": q, "unreal_cm": cm(q)}


def dans_le_repere_exporte(r, quart, bloc=None):
    """Passe la fiche de gestes dans le repère du FBX, ajoute les cm d'Unreal et applique les choix de la fiche. Rend None si désactivée."""
    bloc = bloc or {}
    if r is None or bloc.get("actif") is False:
        return None
    t = r["tenue"]
    md, mg = t["main_droite"], t["main_gauche"]
    t["axe_poignee_m"] = _tourne(t["axe_poignee_m"], quart)
    t["main_droite"], t["main_gauche"] = _point(md, quart), _point(mg, quart)
    r["repere_origine"] = "sol"
    if r["portable"] and md is not None:                          # repère de l'objet porté : origine dans la main droite
        d, g = _tourne(md, quart), _tourne(mg, quart) if mg is not None else None
        r["porte"] = {"origine": "main_droite", "main_gauche": _point(P(g[0] - d[0], g[1] - d[1], g[2] - d[2]), False) if g else None,
                      "pivot_objet": _point(P(-d[0] + 0.0, -d[1] + 0.0, -d[2] + 0.0), False)}
    for u in r["usages"]:
        f = _tourne(u.pop("regard"), quart)
        u["regard_m"] = f
        u["rotation_deg"] = [0.0, 0.0, round(math.degrees(math.atan2(f[1], f[0])), 1) + 0.0]
        for k in ("position", "main_droite", "main_gauche"):
            u[k] = _point(u[k], quart)
    for o in r["os"]:
        o["pivot"] = _point(o["pivot"], quart)
        o["axe"] = _tourne(o["axe"], quart)
        o["maillage_separe"] = bool(o["maillage"])
    for a in r["animations"]:
        for piste in a["pistes"]:
            for k in ("rotation_deg", "translation_m"):
                if k in piste:
                    piste[k] = [[i, _tourne(val, quart)] for i, val in piste[k]]
    for k in ("posture", "rangement"):
        if k in bloc:
            t[k] = bloc[k]
    for k in ("animation_personnage", "gestes", "note"):
        if k in bloc:
            r[k] = bloc[k]
    return r


# ------------------------------------------------------------------ contrôles (utilisés par tools/modele.py)
def verifie_bloc(bloc):
    """Erreurs du bloc « interaction » d'une fiche."""
    if not isinstance(bloc, dict):
        return ["« interaction » doit être un objet : {\"posture\": ..., \"rangement\": ...}."]
    E = []
    for k, val in bloc.items():
        if k not in CLES_FICHE:
            E.append(f"interaction : clé « {k} » inconnue. Clés permises : {', '.join(CLES_FICHE)}. Les points de prise sont calculés, ne pas les écrire.")
        elif not isinstance(val, CLES_FICHE[k]):
            E.append(f"interaction.{k} : type attendu {CLES_FICHE[k].__name__}.")
    for k, permis in (("posture", POSTURES), ("rangement", RANGEMENTS), ("animation_personnage", ANIMS)):
        if isinstance(bloc.get(k), str) and bloc[k] not in permis:
            E.append(f"interaction.{k} = {bloc[k]!r} non permis. Valeurs possibles : {', '.join(permis)}.")
    for g in bloc.get("gestes") if isinstance(bloc.get("gestes"), list) else []:
        if g not in GESTES:
            E.append(f"interaction.gestes : {g!r} inconnu. Valeurs possibles : {', '.join(GESTES)}.")
    return E


def verifie(r, dims):
    """Erreurs d'une entrée du référentiel (repère exporté). `dims` : dimensions du modèle."""
    E = []
    t = r["tenue"]
    if t["mains"] not in (0, 1, 2) or (t["mains"] >= 1 and not t["main_droite"]) or (t["mains"] == 2 and not t["main_gauche"]):
        E.append("tenue : le nombre de mains ne correspond pas aux points donnés.")
    if t["posture"] not in POSTURES or t["rangement"] not in RANGEMENTS:
        E.append("tenue : posture ou rangement inconnu.")
    if any(g not in GESTES for g in r["gestes"]) or not r["gestes"]:
        E.append("gestes : liste vide ou geste inconnu.")
    loin = max(dims[0], dims[1]) / 2 + 1.6
    haut = dims[2] + 0.6

    def pt(p, nom, marge=loin):
        if p is None:
            return
        x, y, z = p["m"]
        if p["unreal_cm"] != cm(p["m"]):
            E.append(f"{nom} : cm d'Unreal incohérents.")
        if abs(x) > marge or abs(y) > marge or not -0.5 <= z <= haut:
            E.append(f"{nom} : point {p['m']} hors de portée du modèle.")
    for k in ("main_droite", "main_gauche"):
        pt(t[k], k, max(dims[0], dims[1]) / 2 + 0.25)
    for u in r["usages"]:
        if u["action"] not in ACTIONS and u["action"] != "poser":
            E.append(f"usage {u['nom']} : action inconnue.")
        if u["animation_personnage"] not in ANIMS:
            E.append(f"usage {u['nom']} : animation de personnage inconnue.")
        for k in ("position", "main_droite", "main_gauche"):
            pt(u[k], f"usage {u['nom']}.{k}")
    noms = {o["nom"] for o in r["os"]} | {"corps"}
    for o in r["os"]:
        if o["parent"] not in noms:
            E.append(f"os {o['nom']} : parent inconnu.")
        pt(o["pivot"], f"os {o['nom']}")
    for a in r["animations"]:
        if a["etat"] not in (NON_VUE, "en_cours", "finie") or (a["etat"] == "finie" and a["passes"] < PASSES_MIN):
            E.append(f"animation {a['nom']} : état « finie » interdit avant {PASSES_MIN} passes jugées en mouvement.")
        if a["images"] != int(round(a["duree_s"] * IPS)) or a["images"] < 1:
            E.append(f"animation {a['nom']} : images et durée incohérentes.")
        for p in a["pistes"]:
            if p["os"] not in noms:
                E.append(f"animation {a['nom']} : piste sur un os absent ({p['os']}).")
        if any(not 0 <= e["image"] <= a["images"] for e in a["evenements"]):
            E.append(f"animation {a['nom']} : événement hors de l'animation.")
    return E
