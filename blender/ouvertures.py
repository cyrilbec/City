"""Portes et porte-fenêtres ouvertes, portes d'habitation variées, vitrines de rechange.

Mêmes baies, mêmes origines et mêmes teintes (`tint` : menuiserie, `tint2` : encadrement) que `modules.door`, `modules.arch_door` et
`modules.window("french")` : `Builder.pierced` remplace la clé au moment de poser la copie, par hachage de la position, sans tirage de plus.
Derrière une ouverture, une vraie niche de pièce (sol, murs, plafond, fond) : la façade est percée et l'intérieur du bâtiment est creux.
Aucune vitre transparente nouvelle : `carglass` (opaque, sombre) pour les vantaux ouverts, `pane` et `shopglass` comme ailleurs.
"""
import math
import os
import random

import modules
from meshbuf import ID, Frame, MeshBuf, shade
from modules import R, frame, louvre, pane, surround, swing

SOMBRE = ("#3a3129", "#33362f", "#3d3330")


def niche(b, x0, x1, h, D, mur, sol="planks", fond=None):
    """Bout de pièce sombre derrière une baie ouverte ; `fond` : porte intérieure entrebâillée sur une pièce plus claire."""
    y0, y1 = R + .02, R + D
    a, e = x0 - .35, x1 + .35
    b.face([(a, y0, .012), (e, y0, .012), (e, y1, .012), (a, y1, .012)], sol)
    b.face([(a, y1, h + .1), (e, y1, h + .1), (e, y0, h + .1), (a, y0, h + .1)], "clothc", shade(mur, .9))
    b.face([(a, y1, 0), (e, y1, 0), (e, y1, h + .1), (a, y1, h + .1)], "clothc", mur)
    b.face([(a, y0, 0), (a, y1, 0), (a, y1, h + .1), (a, y0, h + .1)], "clothc", shade(mur, .85))
    b.face([(e, y1, 0), (e, y0, 0), (e, y0, h + .1), (e, y1, h + .1)], "clothc", shade(mur, .85))
    for p, q, s in ((a, x0, 1), (x1, e, 1)):                            # retours derrière le tableau
        b.face([(q, y0, 0), (p, y0, 0), (p, y0, h + .1), (q, y0, h + .1)], "clothc", shade(mur, .8))
    b.box(ID, a, e, y1 - .02, y1, .012, .15, "clothc", shade(mur, 1.5))


def magasin(b, x0, x1, h, D, kind=6):
    """Entrée de magasin vue par la porte : parquet, murs clairs, une suspension, et le fond en trompe-l'oeil profond du matériau « boutique »."""
    y0, y1, a, e, mur = R + .02, R + D, x0 - .3, x1 + .3, "#c9b48c"
    b.face([(a, y0, .012), (e, y0, .012), (e, y1, .012), (a, y1, .012)], "planks")
    b.face([(a, y1, 0), (e, y1, 0), (e, y1, h + .1), (a, y1, h + .1)], "boutique", (e - a, h + .1, kind + .15), uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    b.face([(a, y1, h + .1), (e, y1, h + .1), (e, y0, h + .1), (a, y0, h + .1)], "display", "#c9b899")
    b.face([(a, y0, 0), (a, y1, 0), (a, y1, h + .1), (a, y0, h + .1)], "display", shade(mur, .5))
    b.face([(e, y1, 0), (e, y0, 0), (e, y0, h + .1), (e, y1, h + .1)], "display", shade(mur, .5))
    b.frustum(Frame((0, y0 + D * .5, 0)), 0, 0, .13, .04, h - .5, h - .36, 14, "lampglass", smooth=True)
    b.tube([(0, y0 + D * .5, h - .36), (0, y0 + D * .5, h + .1)], .006, "iron")


def vantail(b, a, c, z1, soub, mat, ouvert=None, verre="carglass"):
    """Vantail vitré à petits bois, de a à c ; `ouvert` : angle (rad) vers l'intérieur, gond du côté extérieur de la baie."""
    k = len(b.v)
    y0, y1 = R - .05, R
    frame(b, a, c, .02, z1, y0, y1, .07, mat)
    b.box(ID, a + .07, c - .07, y0 + .01, y1 - .005, .08, soub, mat)
    frame(b, a + .1, c - .1, .13, soub - .05, y0 - .004, y0 + .012, .025, mat)
    b.wall(ID, a + .06, c - .06, soub, z1 - .05, verre, (1, 1, 1), (y0 + y1) / 2)
    b.face([(c - .06, (y0 + y1) / 2 + .002, soub), (a + .06, (y0 + y1) / 2 + .002, soub), (a + .06, (y0 + y1) / 2 + .002, z1 - .05), (c - .06, (y0 + y1) / 2 + .002, z1 - .05)], verre)
    m = (a + c) / 2
    b.box(ID, m - .011, m + .011, y0 + .01, y1 - .005, soub, z1 - .06, mat)
    for q in range(1, 4):
        z = soub + (z1 - soub - .06) * q / 4
        b.box(ID, a + .06, c - .06, y0 + .01, y1 - .005, z - .011, z + .011, mat)
    s = 1 if a < 0 else -1                                             # poignée du côté du battement
    x = (c - .035) if s > 0 else (a + .035)
    b.tube([(x, y0 - .05, 1.02), (x - s * .09, y0 - .05, 1.02)], .008, "gold", n=6)
    b.tube([(x, y0, 1.02), (x, y0 - .05, 1.02)], .008, "gold", n=6)
    if ouvert:
        swing(b, k, a if s > 0 else c, y1, s * ouvert)


def rideau(b, x, h, L, seed):
    """Voilage tiré d'un côté, que l'air gonfle un peu vers la rue."""
    from objets_vie import tissu
    rng = random.Random(seed)
    w = rng.uniform(0, 6)
    tissu(b, lambda u, v: (x + L * u * (1 - .25 * math.sin(math.pi * v)), R + .13 + .03 * math.sin(u * 22 + w) + .07 * math.sin(math.pi * v) * u, h - .06 - (h - .1) * v), 18, 9, "clothc", "#d8d0bb")
    b.tube([(-.75, R + .13, h - .04), (.75, R + .13, h - .04)], .011, "iron", n=6)


def porte_fenetre(w, h, volets, seed=0):
    """Porte-fenêtre de galerie entrouverte : un vantail tourné vers l'intérieur, l'autre fermé, pièce sombre et voilage. Gabarit de `modules.window("french")`."""
    b = MeshBuf()
    surround(b, w, h, False)
    x0, x1, tr = -w / 2, w / 2, h * .8
    frame(b, x0, x1, 0, h, R - .07, R + .02, .055, "trim")
    b.box(ID, x0, x1, R - .06, R, tr - .035, tr + .035, "trim")
    for k in (1, 2):
        x = x0 + w * k / 3
        b.box(ID, x - .012, x + .012, R - .035, R, tr, h, "trim")
    b.wall(ID, x0, x1, tr, h, "carglass", (1, 1, 1), R - .01)
    vantail(b, x0 + .05, -.004, tr - .03, tr * .3, "trim", 1.0 + .35 * (seed % 2))
    vantail(b, .004, x1 - .05, tr - .03, tr * .3, "trim", .0)
    niche(b, x0, x1, h, 1.7, SOMBRE[seed % 3])
    # au fond : une commode, un cadre et une lampe éteinte, à peine lisibles
    y = R + 1.68
    b.box(ID, -.45, .35, y - .4, y, .012, .82, "clothc", "#2a1a10")
    for z in (.3, .56):
        b.box(ID, -.4, .3, y - .412, y - .4, z, z + .02, "clothc", "#120b07")
    b.box(ID, -.3, .1, y - .02, y, 1.35, 1.85, "clothc", "#6a5530")
    b.wall(ID, -.26, .06, 1.39, 1.81, "toile", (.42, .76, 0), y - .022)
    F = Frame((.2, y - .2, .82))
    b.frustum(F, 0, 0, .06, .03, 0, .28, 10, "glossc", "#3f5a5a", smooth=True)
    b.frustum(F, 0, 0, .15, .1, .28, .48, 14, "clothc", "#8f8262", smooth=True)
    rideau(b, -.15, tr, .34, seed)
    if volets in modules.AJAR:
        for s, a in zip((-1, 1), modules.AJAR[volets]):
            k = len(b.v)
            louvre(b, *sorted((s * (w / 2 + .015), s * (w + .015))), .02, h - .01, -.045)
            swing(b, k, s * (w / 2 + .015), -.045, -s * a)
        for x in (x0 - .015, x1 + .015):
            for z in (h * .15, h * .5, h * .85):
                b.box(ID, x - .03, x + .03, -.07, 0, z - .03, z + .03, "iron")
    return b


# ------------------------------------------------------------------ portes du rez-de-chaussée (gabarit de modules.door : 1,2 x 2,85 m)
def _cadre(w, h):
    b = MeshBuf()
    surround(b, w, h, False)
    tr = h * .78
    frame(b, -w / 2, w / 2, 0, h, R - .09, R + .02, .07, "trim")
    b.box(ID, -w / 2, w / 2, R - .07, R, tr - .05, tr + .03, "trim")
    b.box(ID, -w / 2 - .1, w / 2 + .1, -.28, R, -.06, .03, "curb")
    return b, tr


def porte_persiennes(w=1.2, h=2.85):
    """Porte de maison créole : deux vantaux de persiennes fermés, crochet et petite imposte."""
    b, tr = _cadre(w, h)
    pane(b, -w / 2, w / 2, tr, h, R - .01, tr + .03)
    for k in (1, 2):
        x = -w / 2 + w * k / 3
        b.box(ID, x - .012, x + .012, R - .05, R, tr, h, "trim")
    louvre(b, -w / 2 + .07, -.004, .03, tr - .06, R - .07)
    louvre(b, .004, w / 2 - .07, .03, tr - .06, R - .07)
    for s in (-1, 1):
        for z in (.35, 1.05, 1.8):
            b.box(ID, *sorted((s * (w / 2 - .24), s * (w / 2 - .06))), R - .098, R - .09, z, z + .035, "iron")
    b.tube([(-.05, R - .1, 1.12), (.06, R - .1, 1.12)], .007, "iron", n=5)
    return b


def porte_six_panneaux(w=1.2, h=2.85):
    """Porte pleine à six panneaux, heurtoir, fente à courrier et imposte en éventail simplifié."""
    b, tr = _cadre(w, h)
    pane(b, -w / 2, w / 2, tr, h, R - .01, tr + .03)
    for k in range(1, 6):
        a = math.pi * k / 6
        b.tube([(0, R - .035, tr + .04), (.52 * math.cos(a), R - .035, tr + .04 + .5 * math.sin(a))], .01, "trim", n=4)
    x0, x1 = -w / 2 + .07, w / 2 - .07
    b.box(ID, x0, x1, R - .05, R, .02, tr - .05, "paint")
    for a, c in ((x0 + .1, -.05), (.05, x1 - .1)):
        for z0, z1 in ((.18, .78), (.98, 1.6), (1.7, tr - .17)):
            frame(b, a, c, z0, z1, R - .066, R - .05, .03, "paint")
            b.box(ID, a + .07, c - .07, R - .06, R - .05, z0 + .07, z1 - .07, "paint")
    b.box(ID, -.14, .14, R - .06, R - .05, .86, .92, "gold")
    b.frustum(Frame((x1 - .07, R - .09, .98)), 0, 0, .03, .03, 0, .05, 8, "gold")
    b.tube([(-.05, R - .055, 1.68), (-.045, R - .085, 1.58), (0, R - .09, 1.55), (.045, R - .085, 1.58), (.05, R - .055, 1.68)], .009, "gold", n=6)
    b.box(ID, -.05, .05, R - .058, R - .05, 1.55, 1.7, "gold")
    return b


def porte_vitree(w=1.2, h=2.85, ouverte=False):
    """Porte de boutique à deux vantaux vitrés ; ouverte : le vantail de gauche rentré dans le magasin, éclairé au fond."""
    b, tr = _cadre(w, h)
    b.wall(ID, -w / 2 + .07, w / 2 - .07, tr, h - .07, "shopglass", (1, 1, 1), R - .02)
    verre = "carglass" if ouverte else "shopglass"
    vantail(b, -w / 2 + .065, -.004, tr - .06, .62, "paint", 1.45 if ouverte else 0, verre)
    vantail(b, .004, w / 2 - .065, tr - .06, .62, "paint", 0, "shopglass")
    magasin(b, -w / 2, w / 2, h, 1.1)
    if ouverte:
        from objets_vie import texte
        b.box(ID, .1, .42, R - .062, R - .056, 1.42, 1.6, "glossc", "#b3201c")      # pancarte sur le vantail fermé
        texte(b, ID, "OPEN", "black", .26, 1.455, .11, R - .064, "#f4f0e4", "clothc", .27)
        b.tube([(.12, R - .058, 1.6), (.26, R - .055, 1.72), (.4, R - .058, 1.6)], .002, "rubber", n=3)
        b.box(ID, -.42, .42, R + .12, R + .62, .012, .024, "clothc", "#26262a")      # tapis d'entrée
    return b


def porte_arche_ouverte(w=1.3, h=3.25):
    """Porte-fenêtre cintrée, vantail de gauche ouvert sur le magasin. Gabarit de modules.arch_door."""
    b = MeshBuf()
    zs = modules.arched(b, w, h, "trim")
    vantail(b, -w / 2 + .06, -.005, zs - .05, .78, "trim", 1.4, "carglass")
    vantail(b, .005, w / 2 - .06, zs - .05, .78, "trim", 0, "shopglass")
    b.box(ID, -w / 2 - .1, w / 2 + .1, -.2, R, -.08, .02, "curb")
    magasin(b, -w / 2, w / 2, h, 1.1)
    b.box(ID, -.45, .45, R + .12, R + .66, .012, .024, "clothc", "#3a2a22")
    b.box(ID, -.3, -.12, .02, .16, .02, .2, "iron")                                   # cale en fonte qui retient le vantail
    return b


LETTRES = {0: ("MASKS & BEADS", "tarot upstairs"), 1: ("COLD DRINKS", "wine · spirits"), 2: ("FINE ART", "paintings · prints"), 3: ("HATS & LINEN", "since 1938"), 5: ("FRESH FLOWERS", "we deliver"),
           6: ("RARE BOOKS", "bought & sold"), 7: ("SWEET SHOP", "pralines · coffee"), 8: ("RECORDS", "vinyl · sheet music"), 9: ("CURIOS", "estate jewelry")}


def vitre_lettree(b, w, z0, z1, kind, v):
    """Sur une vitrine de rechange : lettres dorées sur la vitre, néon OPEN derrière, autocollants et horaires dans un coin."""
    from objets_vie import texte
    titre, sous = LETTRES.get(kind, ("OPEN DAILY", "come on in"))
    y = R - .024
    if v == 1:
        zt = z0 + (z1 - z0) * .74                                      # dans la travée du milieu, un mot par ligne
        for mot in titre.replace(" & ", " &| ").replace(" ", "|", 0 if "&" in titre else 1).split("|"):
            texte(b, ID, mot.strip(), "serif", 0, zt, .13, y, "#c9a24a", "glossc", w * .27)
            zt -= .14
        texte(b, ID, sous, "sans", 0, zt + .04, .05, y, "#e6d9b0", "glossc", w * .26)
    else:
        x, z = -w * .33, z0 + (z1 - z0) * .72                          # néon OPEN dans son cadre, suspendu derrière la vitre
        for t, col, e in (("OPEN", "#ff2a1c", .13),):
            texte(b, ID, t, "sans", x, z, e, R + .05, col, "neon", w * .24)
        q = [(x + .24 * math.cos(math.tau * i / 28), R + .05, z + .055 + .125 * math.sin(math.tau * i / 28)) for i in range(29)]
        b.tube(q, .008, "neon", "#2a6aff", n=5)
        texte(b, ID, sous, "script", 0, z0 + .12, .1, y, "#efe6cf", "glossc", w * .27)
    x = w * .5 - .17 if v == 1 else w * .5 - .2                        # horaires et cartes acceptées
    b.wall(ID, x - .08, x + .08, z0 + .1, z0 + .3, "clothc", "#efeadc", y)
    for q in range(6):
        b.wall(ID, x - .06, x + .05, z0 + .13 + .024 * q, z0 + .138 + .024 * q, "clothc", "#3a3a3a", y - .002)
    for q, col in enumerate(("#23508c", "#c9962b", "#b3201c")):
        b.wall(ID, x - .08 + .056 * q, x - .036 + .056 * q, z0 + .05, z0 + .08, "clothc", col, y)


BUILD = {"door_persiennes": porte_persiennes, "door_panneaux": porte_six_panneaux, "door_vitree": porte_vitree, "door_ouverte": lambda: porte_vitree(ouverte=True),
         "arch_door_ouverte": porte_arche_ouverte}


def modules_for(used):
    return {k: f() for k, f in BUILD.items() if k in used}


def _h(x, y, sel=0):
    """Tirage stable de 0 à 1 selon la position (au décimètre)."""
    return random.Random(f"{sel}|{round(x * 10)}|{round(y * 10)}").random()


def variante(bd, key, pos, look, w=None):
    """Clé du module à poser à la place de `key` : la baie du plan ne change pas."""
    if os.environ.get("VC_SANS_DECOR") or not bd.city.get("subtropical"):
        return key
    t = _h(pos[0], pos[1])
    if key == "door":
        if look["shop"]:
            return "door_ouverte" if t < .55 else "door_vitree" if t < .85 else "door"
        return "door_persiennes" if t < .3 else "door_panneaux" if t < .55 else "door"
    if key.startswith(("arch_shop", "shop_")) and key[-1].isdigit() and not key.endswith("4"):
        return key + ("" if t < .4 else "b" if t < .72 else "c")
    if key == "arch_door":
        return "arch_door_ouverte" if t < .5 else key
    if key.startswith("win_french_") and look["gallery"] == "gallery" and pos[2] > 3. and t < .07:
        _, _k, ww, hh, state = key.split("_")
        if state not in modules.AJAR:
            return key
        state = ("open", "open3")[int(t * 1000) % 2]                    # deux positions de volets et deux tentures suffisent
        nom = f"porte_fenetre_{ww}_{hh}_{state}"
        if nom not in bd.windows:
            bd.windows[nom] = porte_fenetre(float(ww), float(hh), state, 0 if state == "open" else 1)
        return nom
    return key
