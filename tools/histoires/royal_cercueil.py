"""Écrit l'histoire jouable de la scène 3.3 de « Long Live Royal », « Le cercueil » : unreal/VieuxCarre/Data/histoires/royal_cercueil.

    python tools/histoires/royal_cercueil.py

Le texte vient de docs/royal/scenes/3.3_le_cercueil.md (scene_md.py) : pour changer une réplique, changer la scène et relancer.
Les mesures du tombeau viennent de blender/dur/royal_plan.py, que les modèles (blender/dur/royal*.py) suivent aussi.
Ici : où l'on est, qui est là, les gestes du joueur (étapes « agir »), les plans, les silences, l'ordre.

Doublures, en attendant mieux : le personnage joué (Rémy ou Camille) tient lieu de Jack ; Léontine et Moses sont des passants ;
le cimetière du Garden District tient lieu du vieux cimetière. Les textes d'interface (objectifs, invites) sont ajoutés ici, en
anglais et en français : la scène écrite n'en a pas.
"""
import collections
import json
import math
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
sys.path[:0] = [str(ICI), str(RACINE / "blender" / "dur")]
import royal_plan as plan  # noqa: E402
import film  # noqa: E402
from film import pendant  # noqa: E402
import scene_md  # noqa: E402

ID = "royal_cercueil"
SCENE = scene_md.lire(RACINE / "docs/royal/scenes/3.3_le_cercueil.md")
R = SCENE.repliques

# ---- le lieu : cimetière Sainte-Roseline (Garden District), pelouse libre du fond, à droite de l'allée centrale
CIM = (-23.0, 42.0)                      # origine du lot dans le quartier (m) ; lot : u de -21 à 21, v de 0 (rue) à 36 (fond)


def cim(u, v, z=20):
    """Point du lot du cimetière (m) -> Unreal (cm)."""
    return [round((CIM[0] + u) * 100), round(-(CIM[1] + v) * 100), z]


ORIGINE = cim(13.0, 31.6, 2)             # milieu de la façade du tombeau, au sol : entre le dos du dernier rang de caveaux (v < 29,6) et les fours du fond (v > 34,9), loin de la lampe du tombeau de société (u = 0)
LACET = 180.0                            # la façade regarde l'allée centrale


def T(x, y, z=0.0):
    """Point du repère du tombeau (royal_plan.py) -> Unreal (cm)."""
    return plan.monde((x, y, z), ORIGINE, LACET)


CAP_VERS_TOMBEAU = LACET + 180.0         # regarder la façade
CAP_VERS_PLUS_X = LACET - 90.0           # du côté -x du cercueil, regarder le mort
S = plan.SORTIE

# ---- qui parle, et comment
QUI = {"JACK": "joueur", "LÉONTINE": "leontine", "MOSES": "moses"}
JEU = {"joueur": "Low, dry, unhurried. Deadpan: he jokes when he is afraid.", "leontine": "Dry, practical, never in a hurry, never tender.",
       "moses": "Slow, warm, a little hurt."}
JEU_NUM = {
    "03": "Reading the plaque aloud, then one flat word of disbelief.",
    "11": "Quiet. The joke is over.",
    "16": "Flat surprise, almost to himself.", "17": "Quiet, to himself.",
    "24": "Quiet. He knows this glove.", "25": "Fond, low, almost a smile in the voice.",
    "26": "Very low, flat, no act anymore. He stops in the middle of the sentence.",
    "27": "Flat, like reading a name on a mailbox. No tremble.",
    "44": "Very quiet. The one sentence too many, and this time it costs him.",
    "48": "An order. Firm, not loud.",
    "57": "Softly, to the dead man.", "58": "Softly, to the dead man.", "59": "A plain short prayer, no ceremony.",
    "60": "Low, final.", "63": "Low, to the dead man.",
    "68": "Plain. The first time she says his name.", "69": "Dry, practical. Morning.",
}
APRES_GANT = "Flat, almost low. No performance left in him."      # Jack, de la réplique 26 à la fin de la nuit


def D(num, apres=0.35, **k):
    """La réplique numéro `num` de la scène, à son tour, `apres` secondes après ce qui précède."""
    r = R[num]
    qui = QUI[r.qui]
    jeu = JEU_NUM.get(num) or (APRES_GANT if qui == "joueur" and num.isdigit() and 26 <= int(num) <= 67 else JEU[qui])
    return dict(qui=qui, dit=r.en, jeu=jeu, apres=apres, **k)


def P(apres, **k):
    """Une action sans parole, à son tour (un silence si elle est vide)."""
    return dict(apres=apres, **k)


def son(nom, apres=0.0, volume=1.0, **k):
    """Un bruitage de la scène (tools/histoires/sons_royal_cercueil.json), ou un son du quartier (« /Game/Sons/… »)."""
    return dict(apres=apres, son=nom if nom.startswith("/") else f"{nom}.wav", volume=volume, **k)


# ---- interface : anglais (affiché avec les sous-titres anglais) -> français
UI = collections.OrderedDict([
    ("The Coffin", "Le cercueil"),
    ("Jack opens his own tomb to take back his revolver.", "Jack ouvre son propre tombeau pour reprendre son revolver."),
    ("F  The coffin", "F  Le cercueil"),
    ("Meet Léontine at the tomb.", "Rejoindre Léontine au tombeau."),
    ("F  Take out a screw", "F  Enlever une vis"),
    ("F  Take out the bricks", "F  Enlever les briques"),
    ("F  Pull the coffin", "F  Tirer le cercueil"),
    ("F  Open the lid", "F  Ouvrir le couvercle"),
    ("G  Search the jacket pocket", "G  Fouiller la poche de la veste"),
    ("F  Pick up the black glove", "F  Prendre le gant noir"),
    ("F  Lift the left arm", "F  Soulever le bras gauche"),
    ("F  Take off the white glove", "F  Enlever le gant blanc"),
    ("F  Come closer", "F  S'approcher"),
    ("F  Take it", "F  Le prendre"),
    ("G  Leave it", "G  Le laisser"),
    ("F  Lower the lid", "F  Baisser le couvercle"),
    ("F  Push the coffin back", "F  Repousser le cercueil"),
    ("F  Put a screw back", "F  Remettre une vis"),
])
TICKET, BUT = SCENE.textes["image2"][0], SCENE.textes["but"][0]

# ---- souvenirs du reste du jeu, lus ici (aucune mission ne les écrit encore : -VCHistoireSouvenirs=… pour les essayer)
X1_CACHE, X1_INTERVENU = "royal.x1_cache", "royal.x1_intervenu"
L19_LUE, C1_MOSES = "royal.l19_lue", "royal.c1_moses"
SOMBRE, TUE = "royal.legende_sombre", "royal.tue_sans_defense"
VISAGE = "royal.visage_regarde"          # le joueur a soulevé le linge : geste pas encore jouable
PRIS = f"{ID}.revolver_pris"

# ---- le décor : où est chaque chose, à tout moment
DUR = "/Game/Histoires/Dur/SM_royal_"
EN_PLACE = ["tombeau", "briques_1", "briques_2", "briques_3", "briques_4", "cercueil", "corps", "linge", "linge_leve", "cravate"]
GROUPE = ["cercueil", "couvercle", "corps", "linge", "linge_leve", "cravate", "bras_gant", "bras_nu", "gant_noir", "gant_vide"]   # ce qui sort avec le cercueil
PIVOT = {
    "couvercle": (plan.COUVERCLE["charniere_x"], plan.COUVERCLE["y0"], plan.COUVERCLE["z"]),
    "bras_gant": plan.COUDE, "bras_nu": plan.COUDE,
    "gant_noir": plan.GANT_NOIR, "gant_vide": plan.GANT_NOIR,
    "plaque": (0.0, 0.0, plan.PLAQUE["bas"]),
}
REBORD = (-.36, 1.07, plan.COUVERCLE["z"] + .02)        # le bord du cercueil du côté de Jack, à hauteur des mains du mort (cercueil rentré)
REBORD_SORTI = (REBORD[0], REBORD[1] - S, REBORD[2])      # le même, cercueil tiré
SUR_LUI = (plan.GANT_NOIR[0], plan.GANT_NOIR[1] - S, plan.GANT_NOIR[2])                          # le gant noir posé sur la veste du mort, le temps du choix
PLAQUE_AU_MUR = dict(a=T(plan.LARGEUR / 2 + .22, .62, .02), cap=LACET + 90.0, incline=[-13, 0])   # contre le flanc du tombeau, les mots vers le mur
LEONTINE_0, LEONTINE_1 = T(1.05, -.80), T(.28, -.30 - S)        # à droite de la façade, puis au bout du cercueil, côté tête
MARQUE = T(-.82, 1.07 - S)               # où Jack se tient pour le mort : côté -x, à hauteur des mains
MARQUE_TETE = T(-.80, .50 - S)
CAP_LEONTINE_0 = math.degrees(math.atan2(T(0, -1.2)[1] - LEONTINE_0[1], T(0, -1.2)[0] - LEONTINE_0[0]))
LAMPE_MARCHE = T(-.62, -.30, plan.MARCHE["z"])
ANIM_LAMPE = "selfie"                    # bras levé devant soi : la lampe au-dessus du cercueil (faute d'un geste fait pour)

VIS = [(.444, 1.854), (-.444, 1.854), (.444, 1.066), (-.444, 1.066)]

etat = collections.OrderedDict()         # acteur -> sa présence (a, cap, incline, cache, main…)
for n in EN_PLACE:
    etat[n] = dict(a=T(0, 0), cap=LACET)
for n, p in PIVOT.items():
    etat[n] = dict(a=T(*p), cap=LACET)
etat.update(
    lampe=dict(a=LAMPE_MARCHE, cap=LACET),
    caisse=dict(a=T(-1.05, -.42), cap=LACET + 25),
    seau=dict(a=T(.98, -.30), cap=LACET),
    seau_plein=dict(a=T(.98, -.30), cap=LACET, cache=True),
    cahier=dict(a=T(-1.05, -.42, .24), cap=LACET + 60),
    ticket=dict(a=T(*REBORD_SORTI), cap=LACET + 20, cache=True),
    gant_blanc=dict(a=T(*REBORD), cap=LACET - 15, cache=True),
    gobelet_1=dict(a=T(-.30, -.28, plan.MARCHE["z"]), cap=LACET, cache=True),
    gobelet_2=dict(a=T(.22, -.02, plan.PLAQUE["bas"] - .07), cap=LACET, cache=True),
    leontine=dict(a=LEONTINE_0, vers=T(0, -1.2), anim="idle_neutral_01", regarde="joueur"),
    tournevis=dict(a=T(VIS[0][0], -.004, VIS[0][1]), cap=LACET, cache=True),
    moses=dict(a=T(2.3, -2.6), vers=T(0, 0), anim="idle_neutral_01", si=[C1_MOSES]),
)
# la lune derrière les nuages : froide, elle détache les corps du noir (trois côtés, pour chaque sens de la caméra)
LUNES = dict(lune_1=T(1.5, 1.9, 3.3), lune_2=T(-2.7, .9, 3.1), lune_3=T(.9, -5.4, 3.3))
for n, p in LUNES.items():
    etat[n] = dict(a=p, cap=LACET)
etat["lueur"] = dict(a=T(-.23, plan.TROU[1] - .08 - S, 1.40), cap=LACET)          # Léontine approche la lampe de l'oreille
for n in ("linge_leve", "bras_nu", "gant_vide", "lueur"):
    etat[n]["cache"] = True


def photo():
    """Les présences d'une étape : l'état du décor à son entrée (une reprise retrouve tout à sa place)."""
    return json.loads(json.dumps(etat))


def bouge(nom, p, vitesse, apres=0.0):
    etat[nom]["a"] = p
    return dict(qui=nom, va=[p], vitesse=vitesse, apres=apres)


def pose(nom, apres=0.0, **k):
    etat[nom].update(k)
    a = dict(qui=nom, apres=apres, place=k["a"])
    a.update({c: k[c] for c in ("cap", "incline") if c in k})
    return a


def montre(nom, oui, apres=0.0):
    etat[nom]["cache"] = not oui
    return dict(qui=nom, montre=oui, apres=apres)


def incline(nom, tangage, roulis, vitesse=60.0, apres=0.0):
    etat[nom]["incline"] = [tangage, roulis]
    return dict(qui=nom, incline=[tangage, roulis], incline_vitesse=vitesse, apres=apres)


def groupe(dy, vitesse):
    """Le cercueil et tout ce qu'il contient, à `dy` mètres de sa place (négatif : tiré vers la façade)."""
    out = []
    for n in GROUPE:
        p = PIVOT.get(n, (0, 0, 0))
        out.append(bouge(n, T(p[0], p[1] + dy, p[2]), vitesse))
    return out


def joueur(p, cap):
    return dict(apres=0.0, joueur=p, cap=cap)


# ---- le découpage : une scène de film, où le joueur ne prend la main que pour les gestes et le choix (demandé le 26/12/2026)
def V(x, y, z=0.0):
    """Repère du cercueil une fois tiré."""
    return T(x, y - S, z)


def cadre(nom, de, regarde, champ, apres=0.0, **k):
    """Coupe vers ce plan. `vers`, `regarde_fin`, `champ_fin`, `duree` : le mouvement ; `cacher` : le corps de Jack gênerait."""
    pl = dict(nom=nom, de=de, regarde=regarde, champ=champ)
    if k.pop("cacher", False):
        pl["cacher_joueur"] = True
    pl.update(k)
    return dict(apres=apres, plan=pl)


JACK_FACADE = dict(joueur=T(-.42, -1.02), cap=CAP_VERS_TOMBEAU)
JACK_CERCUEIL = dict(joueur=MARQUE, cap=CAP_VERS_PLUS_X)
_vers_l = math.degrees(math.atan2(LEONTINE_1[1] - MARQUE[1], LEONTINE_1[0] - MARQUE[0]))
JACK_PARLE = dict(joueur=MARQUE, cap=CAP_VERS_PLUS_X + .65 * ((_vers_l - CAP_VERS_PLUS_X + 180) % 360 - 180))      # à demi tourné vers elle : le visage de trois quarts, pas de profil


def large(apres=0.0, nom="large", recul=0.0):
    """Le tombeau dans le cimetière, eux deux devant : on avance à peine."""
    return cadre(nom, T(-1.6, -4.9 - recul, 1.35), T(.12, -.3, 1.30), 46, apres, vers=T(-1.35, -4.4 - recul, 1.4), duree=11, epaule=.15)


def deux(apres=0.0, nom="deux", **k):
    """Jack et Léontine de chaque côté du cercueil sorti."""
    k = dict(dict(vers=T(-1.80, -3.35, 1.70), duree=14, epaule=.15), **k)
    return cadre(nom, T(-1.95, -3.55, 1.72), T(-.16, -.85, 1.50), 42, apres, **k)


# La ligne entre Jack et Léontine. Avant le nom du mort, les visages sont filmés d'au-dessus du cercueil ; « Amos Finch » la franchit,
# une seule fois, et tout ce qui suit est vu de l'autre côté : ce n'est plus la même scène.
BASCULE = False
DEBOUT_L = LEONTINE_1


def jack(apres=0.0, nom="jack", serre=.35, fin=None, duree=12, **k):
    """Le visage de Jack. `fin` : on se resserre jusque-là."""
    if fin is not None:
        k.update(serre_fin=fin, duree=duree)
    k.setdefault("epaule", .2)
    return film.visage(nom, T(-.20, -1.42, 1.48) if BASCULE else V(.22, .80, 1.74), "joueur", MARQUE, serre, apres, lumiere=.6, **k)


def leontine(apres=0.0, nom="leontine", serre=.35, fin=None, duree=10, **k):
    """Léontine au bout du cercueil."""
    if fin is not None:
        k.update(serre_fin=fin, duree=duree)
    k.setdefault("epaule", .2)
    return film.visage(nom, T(-.88, -1.02, 1.66) if BASCULE else V(-.06, .66, 1.94), "leontine", DEBOUT_L, serre, apres, tete=152, **dict(dict(expo=0 if BASCULE else -.5), **k))


def leontine_facade(apres=0.0, nom="leontine_facade", champ=33, **k):
    return cadre(nom, T(-.35, -1.75, 1.60), "tete:leontine", champ, apres, cacher=True, epaule=.15, flou=2.2, **k)


def mains(d=None, g=None, apres=0.0, **k):
    """Les mains de Jack (points du monde, bout des doigts) ; sans rien : il les relâche."""
    m = {c: p for c, p in (("d", d), ("g", g)) if p}
    return dict(apres=apres, mains=dict(m, **k) if m else {})


def mine(nom, force=.4, apres=0.0, qui=None):
    """L'expression de Jack (ou de `qui`), gardée jusqu'à la suivante. Peu : ils cachent ce qu'ils ressentent."""
    return dict(apres=apres, mine=nom, force=force, **(dict(qui=qui) if qui else {}))


def yeux(ou=None, apres=0.0):
    """Où regarde Jack : « leontine », un point, ou rien. Sans cela il fixe la caméra."""
    return dict(apres=apres, qui="joueur", regarde="tete:" + ou if isinstance(ou, str) else ou or "")


LE_MORT, LE_VISAGE, LES_MAINS = V(-.05, .85, 1.28), V(-.03, .50, 1.30), V(-.05, 1.09, 1.36)


def mort(apres=0.0, nom="mort", x=0.0, y=.75, z=1.28, champ=36, recul=(-.52, .0, .62), **k):
    """Penché sur le mort : ce que Jack regarde."""
    k.setdefault("lumiere", 2)
    voir = k.pop("bras", False)
    return cadre(nom, V(x + recul[0], y + recul[1], z + recul[2]), V(x, y, z), champ, apres, **({} if voir else dict(cacher=True)), **k)


def vis(k, apres=0.0):
    """La vis k et la main qui la tourne : vue de l'extérieur de la plaque, le bras de Jack passe de l'autre côté."""
    x, z = VIS[k]
    c = 1 if x > 0 else -1
    return cadre(f"vis_{k + 1}", T(x + c * .50, -.56, z + .15), T(x, -.11, z), 40, apres, vers=T(x + c * .44, -.50, z + .11), duree=5, lumiere=.8 if x > 0 else .3, epaule=.25, flou=4)


def devant(k):
    """Monté sur la marche : du sol, sa main s'arrêtait 20 à 45 cm avant la vis (« [mains] » dans le journal de l'essai)."""
    haut = VIS[k][1] > 1.5
    return dict(apres=0, joueur=T(VIS[k][0] + (-.16 if VIS[k][0] > 0 else -.04), -.34 if haut else -.31, plan.MARCHE["z"]), cap=CAP_VERS_TOMBEAU)


def outil(k):
    """Le tournevis dans la vis k : il est posé là, c'est la main qui a l'air de le tourner (son manche est rond)."""
    return pose("tournevis", a=T(VIS[k][0], -.004, VIS[k][1]), cap=LACET)


def tourne(k, force=70):
    """La main de Jack sur le manche, qui force ; `force=0` : elle attend, posée dessus."""
    x, z = VIS[k]
    return mains(d=T(x, -.075, z + .026), doigts=[T(0, 1)[i] - T(0, 0)[i] for i in (0, 1)] + [0], tourne=force)


E = collections.OrderedDict()


def etape(etape_, type_, suite, objectif=None, **k):
    e = collections.OrderedDict(type=type_)
    if objectif:
        e["objectif"] = objectif
    e["moment"], e["meteo"] = k.pop("moment", "0.6"), k.pop("meteo", "pluie")
    e["presents"] = k.pop("presents", None) or photo()
    if type_ not in ("cinema", "fin"):
        e["reprise"] = [*T(-.95, -1.9), CAP_VERS_TOMBEAU]      # revenir au jeu en pleine scène : devant le tombeau, pas au portail
    e.update(k)
    if suite:
        e["suite"] = suite
    E[etape_] = e


# l'ouverture : la nuit, la pluie, un homme qui entre
etape("ouverture", "cinema", "arrivee", nom="ouverture", joueur=cim(0, 2.6), cap=-90, titre="The Coffin",
      plans=[dict(duree=9, de=cim(-3.6, 11.0, 520), par=cim(-1.9, 9.6, 330), vers=cim(-.55, 8.4, 128), regarde=cim(0, 3.4, 120), regarde_fin=cim(0, 3.0, 128), champ=50, champ_fin=40)])

# 0. le chemin du portail au tombeau, la lampe de Léontine au bout
etape("arrivee", "aller", "plaque", "Meet Léontine at the tomb.", ou=T(0, -1.9), rayon=240,
      essai_chemin=[cim(0, 4), cim(0, 31.2), cim(6, 31.6), T(0, -2.0)], reprise=[*cim(0, 2.0), -90])

# 1. La plaque
pres = photo()
sortie = [dict(apres=.5, **JACK_FACADE), cadre("plaque_vient", T(-.95, -.95, 1.72), T(.05, -.05, 1.45), 40, 0, cacher=True), bouge("plaque", T(0, -.16, plan.PLAQUE["bas"] - .02), 9), D("03", .9),
          pose("plaque", .5, **PLAQUE_AU_MUR), cadre("au_mur", T(1.80, -.50, 1.25), T(.84, .62, .52), 46, lumiere=1.5, epaule=.3), son("marbre_pose", 0, .9), D("04", .4),
          large(.6, "large_2"), D("05", .7), leontine_facade(.2), D("06", .3), D("07", .9)]
etape("plaque", "film", "briques", presents=pres, **JACK_FACADE, garder=True,
      actions=[large(), D("01", 2.6), cadre("plaque_lue", T(-.42, -1.10, 1.66), T(-.10, 0, 1.62), 34, .3, vers=T(.34, -1.02, 1.36), regarde_fin=T(.08, 0, 1.24), duree=7, depart=.5, cacher=True, epaule=.15), D("02", .6), P(.5), devant(0), outil(0), tourne(0, 0), montre("tournevis", True), vis(0)],
      cibles=[dict(nom="vis", a=T(0, -.50, 1.45), invite="F  Take out a screw", fois=4,
                   chaque=[dict(son="vis.wav", volume=.8)], pressions=[[tourne(0), P(1.3), devant(1), outil(1), tourne(1, 0), vis(1)], [tourne(1), P(1.3), devant(2), outil(2), tourne(2, 0), vis(2)], [tourne(2), P(1.3), devant(3), outil(3), tourne(3, 0), vis(3)], [tourne(3), P(1.4), mains(), montre("tournevis", False), son("vis_tombe", 0, .8)]],
                   actions=sortie)])

# 2. Les briques, dans le seau
pres = photo()
pressions = [[montre(f"briques_{k}", False), dict(son=f"brique_{1 + k % 2}.wav", volume=.8)] for k in (4, 3, 2, 1)]
pressions[-1] += [montre("seau", False), montre("seau_plein", True)]
for n, z in enumerate((1.74, 1.55, 1.36, 1.17)):         # les deux mains prennent la rangée, avant qu'elle parte
    pressions[n].insert(0, mains(d=T(.10, .02, z), g=T(-.22, .02, z), duree=1.0))
DEDANS = dict(champ=44, epaule=.1, flou=2.8)       # de la case, au-dessus du cercueil : la première brique tombe, et il y a ses yeux
pressions[0].insert(0, yeux(T(-.05, .75, 1.22)))
pressions[0].insert(0, cadre("dedans", T(-.02, .62, 1.60), "tete:joueur", apres=0, **DEDANS))
etape("briques", "film", "tirer", presents=pres, joueur=T(-.10, -.42, plan.MARCHE["z"]), cap=CAP_VERS_TOMBEAU, garder=True,
      actions=[cadre("briques", T(.66, -.56, 1.70), T(-.04, -.02, 1.46), 50, 0, vers=T(.58, -.52, 1.62), duree=8, lumiere=.8, epaule=.25)],
      cibles=[dict(nom="briques", a=T(0, -.50, 1.45), invite="F  Take out the bricks", fois=4, pressions=pressions,
                   actions=[P(1.2), cadre("bout", T(-.36, -.95, 1.66), T(.02, .35, 1.34), 44, 0, vers=T(-.10, -.38, 1.52), champ_fin=36, duree=7, depart=.4, cacher=True), D("08", 1.6),
                            dict(apres=.2, **JACK_FACADE), leontine_facade(0, "leontine_facade_2"), D("09", .3), large(.2, "large_3"), D("10", .4)])])

# 3. Le poids
pres = photo()
pressions = [[mains(d=T(-.12, .12, 1.36), g=T(-.34, .12, 1.32), duree=9)] + groupe(-.10, 16) + [dict(son="cercueil_glisse.wav", volume=.5, ton=1.06)], [mains(d=T(-.12, .02, 1.36), g=T(-.34, .02, 1.32), duree=9)] + groupe(-.26, 22),
             [mains()] + groupe(-S, 170) + [dict(son="cercueil_glisse.wav", volume=1.0)]]
actions = [P(1.6), yeux(T(-.2, .2, 1.1)), cadre("les_mains_vides", T(.30, -1.75, 1.66), "tete:joueur", 38, 0, lumiere=.8, epaule=.35), D("11", 1.0),
           cadre("menthe", T(-1.25, -2.55, 1.60), "tete:leontine", 38, .3),
           dict(qui="leontine", apres=.2, va=[LEONTINE_1], vitesse=90, regarde="joueur"), D("12", 2.0), deux(.3, "deux_1"), D("13", .3), D("14", .5), P(.8)]
etape("tirer", "film", "couvercle", presents=pres, joueur=T(-.70, -.48), cap=CAP_VERS_TOMBEAU + 0.0, garder=True,
      actions=[cadre("tirer", T(.06, -2.75, 1.02), T(-.04, -.4, 1.36), 52, 0, vers=T(.10, -3.35, 1.02), duree=14, epaule=.4)],
      cibles=[dict(nom="tirer", a=T(-.86, -.42, 1.2), invite="F  Pull the coffin", fois=3, pressions=pressions, actions=actions)])
etat["leontine"] = dict(a=LEONTINE_1, vers=T(0, .6 - S), anim=ANIM_LAMPE, regarde="joueur")
etat["lampe"]["cache"] = True
etat["lampe_main"] = dict(main="leontine", os="Bip01-R-Hand", droit=True, a=LEONTINE_1, cap=LACET)      # elle lève la lampe : désormais dans sa main

# 4. Le couvercle : on voit Jack avant de voir ce qu'il voit
pres = photo()
actions = [yeux(LE_MORT), mains(d=V(-.32, .55, 1.50), g=V(-.32, .95, 1.50), duree=1.3), incline("couvercle", 0, -100, 22), cadre("fente", V(.10, .88, 1.395), "tete:joueur", 52, .75, vers=V(.13, .87, 1.40), champ_fin=44, duree=6, lumiere=1.2), dict(son="couvercle.wav", volume=.8, apres=0.0),
           mine("surprise", .35, 2.2), jack(1.2, "jack_voit", .25, .55, 8), P(2.6),
           cadre("couvercle", V(-.50, .92, 1.96), V(-.02, 1.05, 1.27), 46, 0, vers=V(-.50, .58, 1.92), regarde_fin=V(0, .55, 1.27), duree=9, lumiere=2, cacher=True),
           D("16", 3.4), D("17", 1.8), leontine(.3), D("18", .3), mort(.3, "epaules", x=-.08, y=.74, champ=34), D("19", .3),
           leontine(.2, "leontine_2", .45), D("20", .2), mort(.3, "cravate", y=.74, z=1.30, champ=24), D("21", .7), pendant(1.9, leontine(0, "l_ecoute", .5)), P(.8)]
etape("couvercle", "film", "costume", presents=pres, **JACK_CERCUEIL, garder=True,
      actions=[deux(0, "deux_2"), yeux(V(0, .8, 1.5)), D("15", .8), cadre("fermoirs", V(-.98, .42, 1.84), V(-.33, .76, 1.44), 36, .3, cacher=True)],
      cibles=[dict(nom="couvercle", a=V(-.86, .74, 1.3), invite="F  Open the lid", fois=3,
                   pressions=[[dict(son="fermoir.wav", volume=.8)], [dict(son="fermoir.wav", volume=.8, ton=.95)], []], actions=actions)])

# 5. Le costume : la poche si le joueur veut, puis le gant de Ruby
pres = photo()
le_long = dict(x=-.10, y=.95, z=1.29, champ=46, recul=(-.06, -.16, .74), lumiere=2.6)
poche = dict(nom="poche", facultatif=True, a=V(-.86, .80, 1.3), invite="G  Search the jacket pocket", touche="G", retenir=f"{ID}.ticket",
             actions=[montre("ticket", True), cadre("ticket", V(REBORD[0] - .10, REBORD[1] - .10, REBORD[2] + .30), V(*REBORD), 34, 0, cacher=True),
                      dict(apres=.6, dit=TICKET, duree=4.5), yeux("leontine"), jack(.2, "jack_ticket", .3), D("22", .4), leontine(.2, "leontine_ticket"), D("23", .3),
                      montre("ticket", False, .5), mort(0, "gant_noir_2", **le_long)])
etape("costume", "film", "bras", presents=pres, **JACK_CERCUEIL, garder=True, actions=[mort(0, "gant_noir", **le_long), P(1.0)],
      cibles=[poche, dict(nom="gant_noir", a=V(-.86, 1.20, 1.3), invite="F  Pick up the black glove",
                          actions=[mort(0, "gant_noir_pres", **dict(le_long, champ=34)), D("24", .8), mine("sad", .3), yeux(V(*plan.GANT_NOIR)), jack(.4, "jack_gant", .3, .6, 9), D("25", 1.0), P(1.2)])])

# 6. Le gant blanc : cinq secondes où rien ne s'affiche
pres = photo()
MAIN_LEVEE = (-.05, 1.09, 1.44)
etape("bras", "film", "gant", presents=pres, **JACK_CERCUEIL, garder=True, sans_passer=True,
      actions=[mort(0, "bras", x=-.02, y=1.08, z=1.30, champ=40, recul=(-.46, -.20, .60), bras=True), P(.6)],
      cibles=[dict(nom="bras", a=V(-.86, 1.07, 1.3), invite="F  Lift the left arm",
                   actions=[mains(d=V(-.17, .98, 1.33), g=V(-.24, 1.14, 1.30)), P(.7), incline("bras_gant", 0, plan.LEVE, 20), son("tissu", 0, .8), mains(d=V(-.15, .99, 1.42), g=V(-.23, 1.14, 1.34)),
                            cadre("doigts_vides", V(-.46, .82, 1.86), V(*MAIN_LEVEE), 30, 2.2, lumiere=1.4, vers=V(-.40, .86, 1.78), duree=6), mains(),
                            dict(apres=1.4, son="/Game/Sons/corne_bateau_0", volume=.22), P(2.6)])])
etat["bras_nu"]["incline"] = [0, plan.LEVE]

# 7. La main : vingt secondes, le silence le plus long du jeu (dix sur la main, dix sur eux)
pres = photo()
actions = [mains(d=V(-.06, 1.07, 1.47)), son("gant_ote", .3, .9), P(.7), mains(d=V(-.20, 1.00, 1.58)), P(.25), mains(), montre("bras_gant", False), montre("bras_nu", True),
           cadre("main", V(-.44, .84, 1.82), V(*MAIN_LEVEE), 27, 0, lumiere=1.4, vers=V(-.34, .90, 1.70), duree=11, cacher=True),
           son("souffle_retenu", 1.0, .8), mine("sad", .6, 8.0), yeux(LES_MAINS), jack(1.5, "jack_silence", .55, .95, 12, epaule=0), son("souffle_long", 7.0, .8), D("26", 2.5),
           mort(.6, "main_reposee", x=-.02, y=1.08, z=1.30, champ=36, recul=(-.46, -.20, .60)), incline("bras_nu", 0, 0, 16), son("tissu", 0, .6), P(3.0)]
etape("gant", "film", "finch", presents=pres, **JACK_CERCUEIL, garder=True, sans_passer=True,
      actions=[cadre("doigts_vides_2", V(-.40, .86, 1.78), V(*MAIN_LEVEE), 32, 0, lumiere=1.4)],
      cibles=[dict(nom="main", a=V(-.86, 1.07, 1.3), invite="F  Take off the white glove", actions=actions)])

# 8. Amos Finch, trois questions, « Come look. »
pres = photo()
BASCULE = True
actions = [jack(0, "jack_nom", .75, epaule=0), yeux(LE_VISAGE), mine("", 0), D("27", 1.0), leontine(.2, "l_qui", .5), D("28", .5), yeux("leontine"), jack(.2, "jack_flic", .45), D("29", .3),
           pendant(2.6, leontine(0, "l_ecoute_2", .5)), deux(.4, "deux_devant"), D("30", 1.2), D("31", .7), jack(.2, "jack_main", .5), D("32", .5), D("V5", .6, si=[SOMBRE]),
           mort(.6, "revolver_la", **dict(le_long, champ=36)), D("33", 1.4), yeux(LE_MORT), jack(.3, "jack_vrai", .5), D("34", 1.2),
           cadre("deja_un", V(-.56, .62, 1.94), V(0, .70, 1.27), 44, .4, vers=V(-.60, .70, 2.08), duree=9, lumiere=1.8, cacher=True), D("35", 1.4),
           # trois questions : le cadre se ferme d'un cran à chaque fois
           leontine(1.2, "l_question", .45), D("36", 1.2), yeux("leontine"), jack(.2, "jack_sais_pas", .55), D("37", .7), leontine(.2, "l_marie", .6), D("38", .3),
           yeux(LES_MAINS), jack(.2, "jack_sais_pas_2", .7), D("39", .8), leontine(.2, "l_prevenir", .75), D("40", .3),
           yeux(LE_VISAGE), jack(.3, "jack_savait", .5, .95, 13, epaule=0), D("41", 1.9),
           pendant(8.5, cadre("ce_qu_il_savait", V(-.52, .60, 1.72), V(-.02, .74, 1.28), 38, vers=V(-.52, 1.02, 1.72), regarde_fin=V(-.02, 1.06, 1.29), duree=7, lumiere=1.8, cacher=True)),
           pendant(12.2, jack(0, "jack_savait_2", .95, epaule=0)), leontine(.3, "l_lui", .85, epaule=0), D("42", .3),
           yeux(LES_MAINS), jack(.2, "jack_gaucher", .9, epaule=0), D("43", .7), D("44", 1.6), deux(1.2, "deux_ecrit"), D("45", 1.4),
           D("V6", .8, si=[TUE]), P(1.6, si=[TUE]),
           mort(.6, "linge", x=-.03, y=.50, z=1.29, champ=34, recul=(-.50, .16, .56)), mains(d=V(-.12, .56, 1.37), apres=.4, duree=1.3), montre("linge", False, 1.0), montre("linge_leve", True),
           leontine(1.0, "l_regardez", .4), D("46", .4), yeux("leontine"), jack(.2, "jack_vu", .5), D("47", .3), leontine(.2, "l_venez", .7), D("48", .5, sauf=[VISAGE]), D("V7", .5, si=[VISAGE])]
etape("finch", "film", "trou", presents=pres, **JACK_PARLE, garder=True, actions=actions)

# 9. Le trou : le joueur s'approche
pres = photo()
t = plan.TROU                            # penché dans le cercueil, contre la paroi : le trou est sous l'oreille et regarde de côté
trou = cadre("trou", V(-.262, t[1] + .070, t[2] + .060), V(t[0], t[1], t[2] + .010), 50, 0, vers=V(-.262, t[1] + .062, t[2] + .030),
             regarde_fin=V(t[0], t[1], t[2] + .004), champ_fin=36, duree=5, cacher=True)
etape("trou", "film", "route", presents=pres, **JACK_PARLE, garder=True, actions=[leontine(0, "l_attend", .75)],
      cibles=[dict(nom="trou", a=V(-.62, .42, 1.3), invite="F  Come closer",
                   actions=[montre("lueur", True), trou, mine("sad", .3, qui="leontine"), D("49", 2.4), P(2.6), montre("lueur", False), mine("fear", .4), yeux(LE_VISAGE), film.creuser("jack_trou", T(-.12, -1.62, 1.66), T(-.38, -1.02, 1.66), "tete:joueur", MARQUE, 24, 5, lumiere=.6), P(3.2)])])

# 10. La route, la lettre, la prière, la cravate
pres = photo()
actions = [jack(0, "jack_route", .35, .85, 18), yeux(LE_VISAGE), mine("anger", .3), montre("linge_leve", False), montre("linge", True),
           D("50", .8, sauf=[L19_LUE]), D("V3", .8, si=[L19_LUE]), mine("", 0, qui="leontine"), leontine(.2, "l_suivait", .6), D("51", .4), yeux("leontine"), jack(.2, "jack_vingt_ans", .7), D("52", .4), D("53", 1.2),
           cadre("dessous", T(-2.0, -2.3, .72), T(.05, .30, .80), 40, .6, vers=T(-1.55, -1.75, .70), duree=8, depart=.6), D("54", 1.4),
           leontine(.4, "l_lettre", .5), D("55", .8), yeux(LE_MORT), jack(.3, "jack_papiers", .6, .9, 9), D("56", 1.0),
           cadre("priere", T(-1.9, -3.4, 2.6), T(0, -.7, 1.25), 38, .6, par=T(-2.4, -3.9, 3.0), vers=T(-2.2, -4.7, 3.7), duree=24, depart=1.5), mine("sad", .25, qui="leontine"), D("57", 2.0), D("58", 1.6), D("59", 1.2), D("V4", 1.0, si=[C1_MOSES]),
           mort(1.0, "cravate_2", y=.74, z=1.30, champ=26), montre("cravate", False, 1.4), D("60", .6), P(.6),
           pose("gant_noir", 0, a=T(*SUR_LUI), cap=LACET)]
etape("route", "film", "revolver", presents=pres, **JACK_PARLE, garder=True, actions=actions)

# 11. Le revolver : le jeu ne dit pas quel choix est le bon
pres = photo()
ici, dedans = V(-.86, 1.07, 1.3), V(*plan.GANT_NOIR)
prendre = [montre("gant_noir", False), pose("gant_vide", 0, a=dedans, cap=LACET), montre("gant_vide", True), mine("sad", .4), yeux(LE_VISAGE), jack(0, "jack_prend", .5, .8, 7), D("61", .7),
           mort(.4, "gant_vide", **le_long), D("62", 1.6), P(.8)]
etat["gant_noir"]["cache"], etat["gant_vide"]["cache"] = False, True
laisser = [pose("gant_noir", 0, a=dedans, cap=LACET), mort(0, "gant_laisse", **le_long), D("63", 1.2), P(.8)]
etape("revolver", "film", "baisser", presents=pres, **JACK_CERCUEIL, garder=True,
      actions=[film.dessus("le_choix", V(-.20, .80, 1.30), 175, [T(0, 1)[0] - T(0, 0)[0], T(0, 1)[1] - T(0, 0)[1]], 52, champ_fin=44, roulis=0, roulis_fin=5, duree=22, lumiere=2.6), P(1.4)],
      cibles=[dict(nom="prendre", a=ici, invite="F  Take it", issue="pris", retenir=PRIS, actions=prendre),
              dict(nom="laisser", a=ici, invite="G  Leave it", touche="G", issue="laisse", actions=laisser)])
# elle revient à droite de la façade pendant qu'il referme
# selon le choix : le gant plein à sa place, ou le gant vide
etat["gant_noir"]["sauf"], etat["gant_vide"]["si"] = [PRIS], [PRIS]
etat["gant_vide"]["cache"] = False

# 12. Refermer
pres = photo()
etape("baisser", "film", "repousser", presents=pres, **JACK_CERCUEIL, garder=True, actions=[deux(0, "deux_fin")],
      cibles=[dict(nom="baisser", a=V(-.86, .74, 1.3), invite="F  Lower the lid",
                   actions=[mains(d=V(-.20, .55, 1.62), g=V(-.20, .95, 1.62), duree=1.3), incline("couvercle", 0, 0, 70), dict(apres=1.4, son="couvercle_ferme.wav", volume=.9), P(.6)])])
pres = photo()
etat["leontine"] = dict(a=LEONTINE_0, vers=T(0, -1.2), anim=ANIM_LAMPE, regarde="joueur")
actions = groupe(0.0, 190) + [dict(apres=0.0, son="cercueil_glisse.wav", volume=.9, ton=.95), P(1.6), yeux(T(-.05, .75, 1.22)),
                              cadre("dedans_2", T(-.02, .62, 1.70), "tete:joueur", apres=0, **DEDANS), D("V2", .4, si=[X1_INTERVENU])]
for k in (1, 2, 3, 4):
    actions += [montre(f"briques_{k}", True, .8), dict(apres=0.0, son=f"brique_{1 + k % 2}.wav", volume=.7, ton=.93)]
actions += [montre("seau_plein", False), montre("seau", True), P(1.8), large(.2, "large_4"), D("64", .6, sauf=[X1_CACHE]), D("V1", .6, si=[X1_CACHE]), P(.4)]
etape("repousser", "film", "revisser", presents=pres, joueur=T(-.62, -1.35), cap=CAP_VERS_TOMBEAU, garder=True,
      actions=[cadre("repousser", T(.10, -3.35, 1.02), T(-.04, -.4, 1.36), 52, 0, vers=T(.06, -2.75, 1.02), duree=14, epaule=.3), dict(qui="leontine", apres=0, place=LEONTINE_0, cap=CAP_LEONTINE_0)],
      cibles=[dict(nom="repousser", a=T(-.30, -.55, 1.2), invite="F  Push the coffin back", actions=actions)])
pres = photo()
remise = pose("plaque", 0, a=T(*PIVOT["plaque"]), cap=LACET, incline=[0, 0])
etat["plaque"] = dict(a=T(*PIVOT["plaque"]), cap=LACET, incline=[0, 0])       # sans « incline », elle garde le penché qu'elle avait contre le mur
pres["plaque"] = dict(etat["plaque"])
etape("revisser", "film", "nuit", presents=pres, **JACK_FACADE, garder=True,
      actions=[cadre("plaque_relue", T(.55, -1.65, 1.70), T(-.02, 0, 1.46), 38, 0, vers=T(.42, -1.40, 1.66), duree=12, epaule=.15), D("65", 1.8), D("66", .6), D("67", .8), P(.6), devant(0), outil(0), tourne(0, 0), montre("tournevis", True), vis(0)],
      cibles=[dict(nom="revisser", a=T(0, -.50, 1.45), invite="F  Put a screw back", fois=4,
                   chaque=[dict(son="vis.wav", volume=.8)], pressions=[[tourne(0), P(1.3), devant(1), outil(1), tourne(1, 0), vis(1)], [tourne(1), P(1.3), devant(2), outil(2), tourne(2, 0), vis(2)], [tourne(2), P(1.3), devant(3), outil(3), tourne(3, 0), vis(3)], [tourne(3), P(1.4), mains(), montre("tournevis", False), dict(apres=0, **JACK_FACADE)]],
                   actions=[cadre("large_5", T(-1.35, -3.6, 1.45), T(.12, -.3, 1.40), 44, .8, par=T(-1.7, -4.9, 1.9), vers=T(-2.0, -6.0, 2.9), duree=12, depart=1.5), D("68", 1.4), P(4.5)])])

# 13. Le matin
pres = photo()
loin = [T(.6, -3.2), cim(1.0, 31.4, 2), cim(0.2, 24.0, 2), cim(0.2, 10.0, 2)]
etape("nuit", "cinema", "matin", presents=pres, nom="nuit", joueur=T(-.55, -.80), cap=LACET,
      plans=[dict(duree=11, de=T(-2.3, -4.6, 1.45), vers=T(-2.1, -4.2, 1.45), regarde=T(.1, -.3, 1.25), champ=40,
                  actions=[dict(t=.8, qui="leontine", va=loin, vitesse=85, regarde="")])])
etat["leontine"] = dict(a=T(.75, -1.15), vers=T(0, 0), anim="idle_neutral_01", regarde="joueur")
etat["lampe_main"]["cache"] = True
for n in ("caisse", "cahier", "seau", "gant_blanc", *LUNES):
    etat[n]["cache"] = True
etat["gobelet_1"]["cache"] = etat["gobelet_2"]["cache"] = False
pres = photo()
# la fanfare d'un lycée qui répète, très loin, et faux : chaque instrument décalé d'un quart de ton ou presque
fanfare = [dict(t=t, son=f"/Game/Sons/fanfare_{n}", volume=v, portee=0, ton=h) for t, n, v, h in
           ((1.0, "trompette_0", .10, .955), (2.2, "caisse_0", .08, 1.0), (3.1, "trompette_1", .07, 1.035), (6.5, "trompette_1", .10, .97), (8.0, "trombone_0", .08, 1.05), (12.5, "trompette_0", .10, .94))]
etape("matin", "cinema", "fin", presents=pres, moment="7.2", meteo="couvert", nom="matin", joueur=T(-.55, -.80), cap=LACET, actions=fanfare,
      plans=[dict(duree=8, de=T(-2.6, -4.4, 1.5), vers=T(-2.2, -3.9, 1.45), regarde=T(.1, -.3, 1.2), champ=40),
             dict(duree=9, de=T(-1.5, -3.5, 1.62), vers=T(-1.4, -3.2, 1.62), regarde=T(.12, -.6, 1.48), champ=38,
                  actions=[dict(t=1.2, **D("69", 0)), dict(t=5.0, son="/Game/Sons/balai_trottoir_0", volume=.7), dict(t=7.0, son="/Game/Sons/balai_trottoir_1", volume=.7)])])
E["matin"]["plans"][1]["actions"][0].pop("apres")
E["fin"] = collections.OrderedDict(type="fin", titre="The Coffin", texte=BUT, fin="pris_ou_laisse")

# ---- l'histoire
acteurs = collections.OrderedDict()
acteurs["leontine"] = dict(genre="personne", corps="Female_Adult_02", tete="Leontine", sexe="F", nom="Léontine",
                           voix="Soixante et onze ans. Sèche, pratique, jamais pressée, jamais tendre dans la voix. Parle aux morts plus doucement qu'aux vivants.",
                           voix_en="A seventy-one-year-old woman from New Orleans, light Southern accent, slightly husky aged voice. Dry, practical, never in a hurry, never tender in tone.",
                           graine=7)
acteurs["moses"] = dict(genre="personne", corps="Male_Adult_05", sexe="M", nom="Moses",
                        voix="Vieil homme, voix grave et lente.",
                        voix_en="A man in his seventies from New Orleans, light Southern accent. Deep, slow, warm voice.", graine=5)
piece_lampe = dict(genre_piece="lampe", p=[0, 0, 17], candelas=11, rayon=950, couleur=[1.0, .62, .30], ombres=True, vacille=.12)
for n in list(etat):
    if n in acteurs:
        continue
    modele = "gobelet" if n.startswith("gobelet") else n
    piece = dict(mesh=DUR + modele)
    if n == "lampe_main":                # la même, pendue sous la main : l'anse à l'origine
        acteurs[n] = dict(genre="decor", pieces=[dict(mesh=DUR + "lampe", p=[0, 0, -29], sans_ombre=True), dict(piece_lampe, p=[-45, 0, 42], candelas=5), dict(piece_lampe, p=[0, 0, -17], candelas=.5, rayon=160, ombres=False)])
    elif n == "lampe":
        piece["sans_ombre"] = True       # sinon le corps de la lampe cache sa flamme
        acteurs[n] = dict(genre="decor", pieces=[piece, piece_lampe])
    elif n in LUNES:
        acteurs[n] = dict(genre="decor", pieces=[dict(genre_piece="lampe", p=[0, 0, 0], candelas={"lune_1": 12, "lune_2": 7, "lune_3": 4}[n], rayon=900, couleur=[.55, .69, 1.0], ombres=n == "lune_1")])
    elif n == "lueur":
        acteurs[n] = dict(genre="decor", pieces=[dict(genre_piece="lampe", p=[0, 0, 0], candelas=.6, rayon=90, couleur=[1.0, .62, .30], vacille=.12)])
    elif n in ("tombeau", "cercueil"):
        acteurs[n] = dict(genre="decor", collision=True, **piece)
    else:
        acteurs[n] = dict(genre="decor", **piece)

fr = collections.OrderedDict(UI)
fr.update(SCENE.fr())
fr.pop(SCENE.textes["plaque"][0])        # la plaque se lit sur le marbre : son français n'est le sous-titre de rien ici

histoire = collections.OrderedDict(
    titre="The Coffin", ordre=1, resume="Jack opens his own tomb to take back his revolver.", niveau="garden", duree="9 minutes",
    genres=["Long Live Royal"], langue="en", image=dict(grain=.18, vignette=.55, contraste=1.06, saturation=.94, ombres=[.90, .97, 1.08], lumieres=[1.05, 1.0, .93]), personnage="remy", vider=dict(a=T(0, -10), rayon=6000, objets=["fougere", "herbe_fente", "mousse_coussin"]), debut="ouverture",
    depart=dict(a=cim(0, 2.0), cap=-90),
    decouverte=dict(a=cim(0, -1.6), rayon=320, invite="F  The coffin", presents={}),
    noms=dict(joueur="Jack", leontine="Léontine", moses="Moses"),
    voix_joueur=dict(sexe="M", graine=11,
                     voix_en="A fifty-year-old man from New Orleans, light Southern accent. The dry, slightly rough voice of a smoker who had to quit. Short sentences, low and unhurried."),
    acteurs=acteurs, fr=fr, etapes=E, dialogues={})


def main():
    d = RACINE / "unreal/VieuxCarre/Data/histoires" / ID
    d.mkdir(parents=True, exist_ok=True)
    (d / "histoire.json").write_text(json.dumps(histoire, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    dites = set()

    def parcours(x):
        if isinstance(x, dict):
            if isinstance(x.get("dit"), str) and x.get("qui"):
                dites.add(x["dit"])
            for v in x.values():
                parcours(v)
        elif isinstance(x, list):
            for v in x:
                parcours(v)
    parcours(E)
    manque = [r.num for r in R.values() if r.en not in dites]
    print(f"{ID} : {len(E)} étapes, {len(dites)} répliques de la scène sur {len(R)} ; non jouées : {', '.join(manque) or 'aucune'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
