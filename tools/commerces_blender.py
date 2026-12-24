"""Intérieurs des commerces (essai de Bourbon Street) : coques des salles, vraies devantures, vantaux et meubles partagés. Lancé dans Blender :
    blender -b --factory-startup --python-exit-code 1 -P tools/commerces_blender.py -- [out/vieux_carre] [--part=k/n] [--ids=742,739 [--apercu]] [--controle]
Toute la ville : quatre processus, --part=0/4 à 3/4 (une à deux minutes) ; --controle : placement et accès vérifiés, rien d'écrit.
Lit city.json et unreal/instances.bin (place des baies), sans ville.blend et sans rien changer à la ville. Écrit out/<ville>/unreal/commerces/ :
un FBX par meuble partagé (`com_*`), par salle (`salle_<id>`), par vantail, et manifest.json (places des meubles, lampes, baies à remplacer).
Le niveau n'est pas touché : le greffon VCCommerces pose tout quand on approche et libère tout quand on s'éloigne (docs/UNREAL.md, « Commerces »).

Repère d'une salle : x le long de la façade (0..L), y vers l'intérieur (0 = nu extérieur de la façade), z = 0 au dessus du trottoir ; les meubles
regardent vers -y. Graine fixe par bâtiment : même fiche, même salle."""
import json
import math
import random
import struct
import sys
import types
import zlib
from pathlib import Path

import bpy
import numpy as np

RACINE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RACINE / "blender"), str(RACINE / "tools")]
import commerce
import commerces_meubles as CM
import modules
import objets_vie
import ouvertures
import quotidien                                            # enregistre les angles de volets de plus (modules.AJAR)
from meshbuf import ID, Frame, MeshBuf, lin, shade

# export_unreal.py lance main() dès l'import : on n'en prend que les définitions (réglages FBX, triangulation)
_src = (RACINE / "blender" / "export_unreal.py").read_text(encoding="utf-8")
export_unreal = types.ModuleType("export_unreal_defs")
export_unreal.__file__ = str(RACINE / "blender" / "export_unreal.py")
exec(compile(_src[:_src.rindex("\nmain()")], "export_unreal.py", "exec"), export_unreal.__dict__)

TAU, R, MUR = 2 * math.pi, modules.R, .30                   # MUR : nu intérieur du mur de façade
GENRES = {0: "curiosites", 1: "bar", 2: "galerie", 3: "chapelier", 5: "fleuriste", 6: "librairie", 7: "patisserie", 8: "disquaire", 9: "antiquaire"}
APPART = 20
GENRES_TOUS = {**GENRES, APPART: "appartement"}
VERRE = "shopglass"
rien = lambda *a, **k: None


# ------------------------------------------------------------------ outils
def peint(b, teinte=None, teinte2=None):
    """Matériaux à teinte par copie ramenés à des couleurs de sommet ; faux intérieurs ramenés à une vitre."""
    noms = {k: m for m, k in b.mats.items()}
    n = 0
    for f, (k, t) in enumerate(zip(b.mat, b.sizes)):
        m = noms[k]
        c = None
        if m == "paint":
            m, c = "trimc", teinte
        elif m == "trim":
            m, c = "trimc", teinte2
        elif m == "display":
            m = "glossc"
        elif m in ("carglass", "pane"):
            m, c = VERRE, (1, 1, 1)
        elif m == "lampglass":                               # ne brille que la nuit dans la ville : ici la lampe est allumée dès qu'on entre
            m, c = "neon", (1., .8, .52)
        elif m == "toilev":
            m = "toile"
        if c is not None:
            b.col[n:n + t] = [lin(c)] * t
        b.mat[f] = b.mats.setdefault(m, len(b.mats))
        n += t
    utiles = sorted(set(b.mat))
    noms = {k: m for m, k in b.mats.items()}
    b.mats = {noms[k]: i for i, k in enumerate(utiles)}
    b.mat = [utiles.index(k) for k in b.mat]
    return b


def tourne(P, p):
    return P[0] - p[0], P[1] - p[1]


def moulure(b, F, L, z0, prof, mat, col):
    """Profil (saillie, hauteur) tiré le long de F ; la saillie va vers -d."""
    for (d0, a), (d1, e) in zip(prof, prof[1:]):
        b.face([F.p(0, -d0, z0 + a), F.p(L, -d0, z0 + a), F.p(L, -d1, z0 + e), F.p(0, -d1, z0 + e)], mat, col)


def cadre(b, F, s0, s1, z0, z1, mat, col, t=.05, e=.018, d=0.):
    for a, c, p, q in ((s0, s1, z0, z0 + t), (s0, s1, z1 - t, z1), (s0, s0 + t, z0 + t, z1 - t), (s1 - t, s1, z0 + t, z1 - t)):
        b.box(F, a, c, d - e, d, p, q, mat, col)


def rond(b, x, y, z0, prof, mat, col, n=20):
    F = Frame((x, y, z0))
    for (r0, a), (r1, e) in zip(prof, prof[1:]):
        b.frustum(F, 0, 0, max(r0, .001), max(r1, .0002), a, e, n, mat, col, smooth=True, cap=False)


# ------------------------------------------------------------------ meubles partagés (origine au sol, au milieu du devant)
BOIS, BOIS2, LAITON = "#3a2113", "#5b3a22", "gold"


def comptoir(haut="#2b1a10", bas=BOIS):
    """Tronçon de comptoir d'un mètre : panneaux, dessus débordant, repose-pied de laiton ; le client est du côté -y."""
    b = MeshBuf()
    b.box(ID, -.5, .5, .06, .55, .1, 1.03, "trimc", bas)
    b.box(ID, -.5, .5, .1, .55, 0, .1, "trimc", shade(bas, .4))
    b.box(ID, -.5, .5, -.06, .6, 1.03, 1.08, "glossc", haut)
    for s in (-.25, .25):
        cadre(b, Frame((s, .06, 0)), -.225, .225, .18, .95, "trimc", bas, .045, .02)
        cadre(b, Frame((s, .06, 0)), -.15, .15, .26, .87, "trimc", shade(bas, 1.35), .02, .01)
    b.tube([(-.5, -.08, .2), (.5, -.08, .2)], .02, LAITON, n=8, smooth=True)
    b.tube([(0, .06, .2), (0, -.08, .2)], .012, LAITON, n=6)
    return b


def caisse():
    b = MeshBuf()
    b.box(ID, -.2, .2, .1, .46, 0, .09, "glossc", "#1c1a18")
    b.box(ID, -.17, .17, .22, .25, .16, .4, "glossc", "#111214")
    b.box(ID, -.03, .03, .25, .29, .09, .3, "glossc", "#1c1a18")
    b.box(ID, -.34, -.24, .16, .32, 0, .05, "glossc", "#26282b")
    b.frustum(Frame((.31, .28, 0)), 0, 0, .06, .075, 0, .15, 16, VERRE)          # bocal à pourboires
    for k in range(5):
        b.box(Frame((.31, .28, .01 + .012 * k), (math.cos(k * 1.7), math.sin(k * 1.7))), -.05, .03, -.02, .02, 0, .003, "clothc", "#8fa57c")
    return b


def bouteilles(b, x0, x1, y, z, rng, pas=.088):
    x = x0 + pas / 2
    while x < x1 - pas / 3:
        h, r = rng.uniform(.2, .25), rng.uniform(.031, .039)
        c = rng.choice(("#2f5a35", "#7a3d14", "#b98a3a", "#8c1f24", "#d9c79a", "#23332c", "#c86a1e", "#e6e2d6"))
        rond(b, x, y + rng.uniform(-.015, .015), z, ((r, 0), (r, h * .72), (.013, h * .9), (.013, h * 1.22), (.0, h * 1.22)), "glossc", c, 12)
        rond(b, x, y, z, ((r + .001, h * .22), (r + .001, h * .58)), "clothc", rng.choice(("#efe6cf", "#1b1b1b", "#d8c58a", "#a33b2c")), 12)
        x += pas


def arriere_bar(v):
    """Arrière-bar de 1,2 m : meuble bas, miroir, trois rangs de bouteilles, corniche."""
    b, rng = MeshBuf(), random.Random(300 + v)
    b.box(ID, -.6, .6, 0, .42, .08, .92, "trimc", BOIS)
    b.box(ID, -.6, .6, -.03, .42, .92, .96, "glossc", "#2b1a10")
    for s in (-.3, .3):
        cadre(b, Frame((s, 0, 0)), -.27, .27, .14, .86, "trimc", BOIS2, .05)
        rond(b, s + .2, -.03, .5, ((.0, 0), (.014, .005), (.014, .02), (0, .025)), LAITON, (1, 1, 1), 8)
    b.box(ID, -.6, .6, .36, .42, .96, 2.55, "trimc", BOIS)
    b.box(ID, -.54, .54, .352, .36, 1.05, 2.3, "reflecteur")
    for s in (-.6, .54):
        b.box(ID, s, s + .06, .1, .42, .96, 2.45, "trimc", BOIS)
    for k, z in enumerate((.96, 1.42, 1.86)):
        if k:
            b.box(ID, -.54, .54, .16, .36, z - .022, z, "glossc", "#4a2c18")
        bouteilles(b, -.53, .53, .26, z, rng)
        if not k:
            bouteilles(b, -.53, .53, .12, z, rng, .12)
    moulure(b, Frame((-.62, .1, 0)), 1.24, 2.42, ((0, 0), (.03, .03), (.05, .09), (.12, .13), (.12, .17), (-.3, .17)), "trimc", BOIS)
    return b


def tabouret():
    b = MeshBuf()
    rond(b, 0, 0, 0, ((.0, .77), (.17, .77), (.185, .72), (.185, .70), (.0, .70)), "glossc", "#6d1f1d", 22)
    for k in range(4):
        a = TAU * (k + .5) / 4
        b.tube([(.11 * math.cos(a), .11 * math.sin(a), .71), (.21 * math.cos(a), .21 * math.sin(a), 0)], .016, "trimc", BOIS, n=8, smooth=True)
    b.tube([(.178 * math.cos(TAU * k / 20), .178 * math.sin(TAU * k / 20), .24) for k in range(21)], .009, LAITON, n=6, smooth=True)
    return b


def lampe_pendue(chute=.9, col="#1f3a30"):
    """Suspension à abat-jour émaillé. Origine : au plafond."""
    b = MeshBuf()
    b.tube([(0, 0, 0), (0, 0, -chute)], .006, "iron", n=6)
    rond(b, 0, 0, -.03, ((.05, 0), (.05, .03)), "iron", (1, 1, 1), 14)
    rond(b, 0, 0, -chute - .2, ((.2, 0), (.19, .05), (.12, .13), (.05, .17), (.04, .22)), "glossc", col, 26)
    rond(b, 0, 0, -chute - .19, ((.0, -.02), (.035, 0), (.045, .05), (.02, .1)), "lampglass", (1, 1, 1), 12)
    return b


def ventilateur():
    b = MeshBuf()
    b.tube([(0, 0, 0), (0, 0, -.42)], .014, LAITON, n=8, smooth=True)
    rond(b, 0, 0, -.62, ((.0, 0), (.07, .01), (.11, .06), (.11, .14), (.05, .2)), "bronze", (1, 1, 1), 20)
    for k in range(5):
        F = Frame((0, 0, -.52), (math.cos(TAU * k / 5), math.sin(TAU * k / 5)))
        b.box(F, .1, .24, -.02, .02, -.004, .004, "gold")
        P = [F.p(s, d, .01 * d / .07) for s, d in ((.2, -.05), (.66, -.075), (.7, 0), (.66, .075), (.2, .05))]
        b.face(P, "trimc", BOIS2)
        b.face([(x, y, z - .008) for x, y, z in P[::-1]], "trimc", BOIS2)
    rond(b, 0, 0, -.76, ((.0, 0), (.06, .02), (.085, .08), (.05, .14)), "lampglass", (1, 1, 1), 16)
    return b


def chapeau(b, x, y, z, rng):
    c = rng.choice(("#c8ab74", "#e2d3ac", "#2a2422", "#6b4a30", "#8c8478", "#7a1f1c", "#22304a", "#d8cfc0"))
    r, h = rng.uniform(.15, .185), rng.uniform(.1, .13)
    rond(b, x, y, z, ((r, .012), (r * .96, .0), (.098, .008), (.094, h * .8), (.08, h), (.03, h * .93), (0, h * .9)), "clothc", c, 26)
    rond(b, x, y, z, ((.1, .012), (.0975, .04)), "clothc", shade(c, .3) if rng.random() < .7 else "#8c2f39", 26)


def rayon_chapeaux(v):
    """Rayonnage mural de 1,2 m, cinq tablettes de chapeaux."""
    b, rng = MeshBuf(), random.Random(320 + v)
    b.box(ID, -.6, .6, .38, .4, 0, 2.6, "trimc", "#d9ceb4")
    for s in (-.6, .57):
        b.box(ID, s, s + .03, 0, .4, 0, 2.6, "trimc", "#e8dfc8")
    b.box(ID, -.57, .57, 0, .4, 0, .5, "trimc", "#e8dfc8")
    for s in (-.285, .285):
        cadre(b, Frame((s, 0, 0)), -.27, .27, .08, .46, "trimc", "#d9ceb4", .04)
    for k in range(5):
        z = .5 + .42 * k
        b.box(ID, -.57, .57, .0, .38, z, z + .024, "trimc", "#e8dfc8")
        if k < 5:
            for i in range(3):
                chapeau(b, -.38 + .38 * i + rng.uniform(-.02, .02), .19, z + .025, rng)
                if rng.random() < .35:
                    chapeau(b, -.38 + .38 * i, .19, z + .075, rng)
    moulure(b, Frame((-.62, 0, 0)), 1.24, 2.6, ((0, 0), (.04, .05), (.06, .1), (-.4, .1)), "trimc", "#e8dfc8")
    return b


def table_chapeaux(v):
    """Table ronde de présentation : tiges de laiton à trois hauteurs."""
    b, rng = MeshBuf(), random.Random(340 + v)
    rond(b, 0, 0, 0, ((.28, 0), (.26, .04), (.06, .1), (.05, .6), (.12, .7), (.55, .73), (.56, .76), (0, .761)), "trimc", BOIS2, 30)
    for i in range(6):
        a, h = TAU * i / 6, (.14, .34, .24)[i % 3]
        x, y = .37 * math.cos(a), .37 * math.sin(a)
        rond(b, x, y, .76, ((.06, 0), (.05, .012), (.008, .02), (.008, h), (.04, h + .01), (0, h + .012)), LAITON, (1, 1, 1), 12)
        chapeau(b, x, y, .76 + h - .06, rng)
    rond(b, 0, 0, .76, ((.07, 0), (.012, .02), (.012, .62), (.05, .64), (0, .65)), LAITON, (1, 1, 1), 14)
    chapeau(b, 0, 0, 1.35, rng)
    return b


def miroir():
    b = MeshBuf()
    for s in (-.36, .3):
        b.box(ID, s, s + .06, 0, .05, .0, 1.95, "trimc", BOIS)
    b.box(ID, -.36, .36, 0, .05, 1.89, 1.97, "trimc", BOIS)
    b.box(ID, -.36, .36, 0, .05, .1, .18, "trimc", BOIS)
    b.box(ID, -.3, .3, .02, .035, .18, 1.89, "reflecteur")
    for s in (-.33, .33):
        b.tube([(s, -.2, 0), (s, .02, .12), (s, .3, 0)], .02, "trimc", BOIS, n=6)
    return b


def tableau(v):
    """Toile encadrée. Origine : au milieu, contre le mur."""
    b, rng = MeshBuf(), random.Random(360 + v)
    w, h = ((.9, .65), (.6, .85), (1.3, .9), (.5, .5), (.7, 1.), (1.1, .75), (.45, .6), (.8, .8))[v]
    modules.painting(b, ID.at(0, -.032, 0), w, h, rng)
    b.tube([(0, -.02, h / 2 + .02), (0, -.12, h / 2 + .1)], .006, LAITON, n=5)
    b.tube([(-.14, -.12, h / 2 + .1), (.14, -.12, h / 2 + .1)], .016, LAITON, n=8, smooth=True)
    return b


def socle(v):
    """Socle blanc et sculpture."""
    b, rng = MeshBuf(), random.Random(380 + v)
    b.box(ID, -.2, .2, -.2, .2, 0, 1.0, "glossc", "#f0ede6")
    if v:
        rond(b, 0, 0, 1., ((.09, 0), (.06, .04), (.13, .16), (.1, .3), (.035, .36), (.06, .4)), "glossc", "#2b6a5a", 28)
    else:
        P = [(.09 * math.cos(t * 2.5) * (1 - t * .12), .09 * math.sin(t * 2.5) * (1 - t * .12), 1.02 + .55 * t) for t in (k / 26 for k in range(27))]
        b.tube(P, .045, "bronze", n=12, r1=.012, smooth=True)
        b.box(ID, -.1, .1, -.1, .1, 1., 1.025, "stone_smooth")
    return b


def banc():
    b = MeshBuf()
    b.box(ID, -.75, .75, -.22, .22, .38, .46, "clothc", "#33302c")
    for s in (-.65, .6):
        for d in (-.18, .13):
            b.box(ID, s, s + .05, d, d + .05, 0, .38, "trimc", BOIS2)
    return b


POCHETTES = ("#c8402f", "#e0b13a", "#2f5fa0", "#1d1d1f", "#e9e2d0", "#2b6a5a", "#8c5aa0", "#d9793a", "#5a3a26", "#98b0b8")


def pochette(b, F, x, z, rng, c=None):
    """Pochette de disque de 31 cm, dessin simple."""
    c, e = c or rng.choice(POCHETTES), rng.choice(POCHETTES)
    b.box(F, x - .155, x + .155, -.006, 0, z, z + .31, "glossc", c)
    g = rng.randrange(4)
    if g == 0:
        b.face([F.p(x + .1 * math.cos(TAU * q / 24), -.008, z + .15 + .1 * math.sin(TAU * q / 24)) for q in range(24)], "glossc", e)
        b.face([F.p(x + .03 * math.cos(TAU * q / 16), -.01, z + .15 + .03 * math.sin(TAU * q / 16)) for q in range(16)], "glossc", c)
    elif g == 1:
        for q in range(5):
            b.wall(F, x - .13, x - .02 + .03 * q, z + .04 + .05 * q, z + .07 + .05 * q, "glossc", e, -.008)
    elif g == 2:
        b.wall(F, x - .155, x + .155, z + .2, z + .28, "glossc", e, -.008)
        b.wall(F, x - .12, x + .06, z + .05, z + .075, "glossc", e, -.008)
    else:
        b.face([F.p(x - .12, -.008, z + .03), F.p(x + .12, -.008, z + .03), F.p(x + .03, -.008, z + .27)], "glossc", e)


def mur_pochettes(v):
    """Panneau mural de 1,2 m : quinze pochettes sur tasseaux."""
    b, rng = MeshBuf(), random.Random(400 + v)
    F = Frame((0, -.03, 0))
    for k in range(4):
        z = 1.05 + .37 * k
        b.box(ID, -.6, .6, -.05, 0, z - .02, z, "trimc", BOIS2)
        for i in range(3):
            pochette(b, F, -.38 + .38 * i, z + .003, rng)
    return b


def bac_vinyles(v):
    """Bac à disques double face de 1,3 x 0,9 m : quatre cases par côté, pochettes inclinées."""
    b, rng = MeshBuf(), random.Random(420 + v)
    c = "#6a4526"
    b.box(ID, -.65, .65, -.42, .42, .14, .56, "trimc", c)
    b.box(ID, -.6, .6, -.37, .37, 0, .14, "trimc", "#1c140e")
    for s in (-.65, -.336, -.0125, .311, .625):
        b.box(ID, s, s + .025, -.45, .45, .56, .8, "trimc", c)
    for d in (-.45, -.012, .425):
        b.box(ID, -.65, .65, d, d + .025, .56, .82 if abs(d) < .1 else .74, "trimc", c)
    for i in range(4):
        for t in (0, 1):
            xc, n = -.4875 + .325 * i, rng.randint(15, 24)
            for q in range(n):
                y = -.415 + .43 * t + .36 * q / n
                col = rng.choice(POCHETTES)
                z, k = .6, .06 + .05 * q / n
                P = [(xc - .148, y, z), (xc + .148, y, z), (xc + .148, y + k, z + .3), (xc - .148, y + k, z + .3)]
                b.face(P, "glossc", col)
                b.face([(x, yy + .004, zz) for x, yy, zz in P[::-1]], "glossc", shade(col, .7))
                b.face([P[3], P[2], (P[2][0], P[2][1] + .004, P[2][2]), (P[3][0], P[3][1] + .004, P[3][2])], "clothc", "#e9e2d0")
            b.box(ID, xc - .06, xc + .06, -.42 + .43 * t + .2, -.42 + .43 * t + .204, .9, .96, "clothc", "#f1ecdc")
    return b


def platine():
    """Poste d'écoute : meuble, platine, ampli, casque."""
    b = MeshBuf()
    b.box(ID, -.5, .5, 0, .5, .1, .85, "trimc", BOIS2)
    b.box(ID, -.47, .47, .03, .47, 0, .1, "trimc", "#1c140e")
    for s in (-.25, .25):
        cadre(b, Frame((s, 0, 0)), -.23, .23, .14, .81, "trimc", BOIS, .035)
    b.box(ID, -.45, .0, .06, .42, .85, .93, "glossc", "#23211f")
    rond(b, -.25, .24, .93, ((.15, 0), (.15, .012), (0, .013)), "glossc", "#0c0c0d", 32)
    rond(b, -.25, .24, .943, ((.05, 0), (0, .001)), "clothc", "#c8402f", 20)
    b.tube([(-.05, .36, .96), (-.06, .2, .965), (-.14, .14, .955)], .005, "alloy", n=6)
    b.box(ID, .06, .45, .08, .42, .85, .97, "glossc", "#8d8f92")
    for k in range(4):
        F = Frame((.12 + .09 * k, .08, .91))
        b.box(F, -.018, .018, -.02, 0, -.018, .018, "glossc", "#1a1a1c")
    return b


def piano():
    b = MeshBuf()
    c = "#1d120c"
    b.box(ID, -.74, .74, .28, .62, 0, 1.24, "glossc", c)
    b.box(ID, -.77, .77, .24, .65, 1.24, 1.28, "glossc", c)
    b.box(ID, -.74, .74, .0, .3, .6, .7, "glossc", c)
    b.box(ID, -.66, .66, .02, .18, .7, .722, "glossc", "#efe9da")
    for k in range(1, 47):
        x = -.66 + 1.32 * k / 47
        b.box(ID, x - .0008, x + .0008, .02, .18, .722, .7225, "clothc", "#5a554c")
        if k % 7 not in (0, 3):
            b.box(ID, x - .007, x + .007, .08, .18, .722, .737, "glossc", "#0c0c0d")
    for s in (-.74, .68):
        b.box(ID, s, s + .06, .0, .28, .7, .8, "glossc", c)
        b.box(ID, s, s + .06, .03, .1, 0, .6, "glossc", c)
    for s in (-.36, .36):
        cadre(b, Frame((s, .28, 0)), -.32, .32, .8, 1.18, "glossc", shade(c, 1.8), .03, .012)
    b.box(ID, -.3, .3, .2, .24, .86, 1.12, "clothc", "#efe6cf")
    b.box(ID, -.35, .35, -.55, -.23, .44, .5, "clothc", "#5e1a1a")
    for s in (-.32, .28):
        for d in (-.53, -.29):
            b.box(ID, s, s + .04, d, d + .04, 0, .44, "glossc", c)
    return b


def vitrine_gateaux(v):
    """Comptoir réfrigéré de 1,2 m : gâteaux, beignets, macarons, tartes sous verre."""
    b, rng = MeshBuf(), random.Random(440 + v)
    b.box(ID, -.6, .6, .02, .72, .0, .42, "trimc", "#e9e2d2")
    cadre(b, Frame((0, .02, 0)), -.56, .56, .06, .38, "trimc", "#b9c8bc", .04)
    commerce.window_display(b, -.56, .56, 1.3, 1., .38, rng, 7)
    k = len(b.v)
    b.v = [(x, y - .27 if z > .425 and y > .2 else y, z) for x, y, z in b.v[:k]]
    b.box(ID, -.6, .6, .7, .74, .42, 1.34, "trimc", "#e9e2d2")
    b.box(ID, -.6, .6, .12, .74, 1.34, 1.37, "glossc", "#f4f1ea")
    b.face([(-.6, .02, .42), (.6, .02, .42), (.6, .12, 1.34), (-.6, .12, 1.34)], VERRE)
    for s in (-.6, .588):
        b.box(ID, s, s + .012, .02, .05, .42, .45, "alloy")
    b.tube([(-.6, .02, .43), (.6, .02, .43)], .008, "alloy", n=6)
    b.tube([(-.6, .12, 1.335), (.6, .12, 1.335)], .008, "alloy", n=6)
    return b


ARDOISE = (("BEIGNETS", "3 / 4.50"), ("CAFE AU LAIT", "3.75"), ("PRALINES", "2.25"), ("KING CAKE", "6.00"), ("PECAN PIE", "5.50"))


def ardoise():
    """Grand tableau noir des prix. Origine : au milieu, contre le mur."""
    b = MeshBuf()
    b.box(ID, -.9, .9, -.03, 0, -.5, .5, "clothc", "#1b1f1d")
    cadre(b, Frame((0, -.03, 0)), -.95, .95, -.55, .55, "trimc", BOIS2, .06, .02)
    for i, (t, p) in enumerate(ARDOISE):
        z = .29 - .17 * i
        objets_vie.texte(b, ID, t, "black", -.36, z, .1, -.034, "#efece0", "clothc", .85)
        objets_vie.texte(b, ID, p, "black", .56, z, .09, -.034, "#e8c65a", "clothc", .4)
    return b


def enseigne(txt, col):
    """Mot en néon sur tôle noire. Origine : au milieu, contre le mur."""
    b = MeshBuf()
    L = .19 * len(txt) + .2
    b.box(ID, -L / 2, L / 2, -.03, 0, -.2, .2, "glossc", "#121214")
    objets_vie.texte(b, ID, txt, "black", 0, -.11, .24, -.05, col, "neon", L - .2)
    return b


def etabli_fleurs():
    """Table de fleuriste : papier, ruban, ciseaux, seaux de bouquets."""
    b, rng = MeshBuf(), random.Random(460)
    b.box(ID, -.9, .9, 0, .7, .86, .92, "trimc", "#8a6a48")
    for s in (-.86, .78):
        for d in (.04, .58):
            b.box(ID, s, s + .08, d, d + .08, 0, .86, "trimc", "#e8dfc8")
    b.box(ID, -.86, .86, .06, .64, .25, .28, "trimc", "#8a6a48")
    b.tube([(-.75, .55, .98), (-.05, .55, .98)], .05, "clothc", "#b58d5e", n=14, smooth=True)
    b.box(ID, -.6, -.1, .12, .48, .92, .923, "clothc", "#c9a678")
    commerce.bouquet(b, rng, -.32, .3, .96, .1, .22, 16)
    for i, c in enumerate(("#b3173a", "#e8c65a", "#efe6cf")):
        rond(b, .1 + .11 * i, .55, .92, ((.045, 0), (.045, .03), (0, .031)), "clothc", c, 16)
    for x in (.42, .7):
        rond(b, x, .34, .92, ((.07, 0), (.1, .24), (.096, .24), (.07, .02)), "glossc", "#b9bec2", 18)
        commerce.bouquet(b, rng, x, .34, 1.1, .13, .3, 18)
    for i in range(5):
        rond(b, -.6 + .3 * i, .35, .28, ((.09, 0), (.13, .26), (.125, .26), (.09, .02)), "glossc", ("#b9bec2", "#c98a5a", "#4f7a8a")[i % 3], 18)
    return b


def gradins_fleurs(v):
    """Gradins muraux de 1,4 m, trois rangs de seaux fleuris."""
    b, rng = MeshBuf(), random.Random(470 + v)
    for k in range(3):
        y, z = .12 + .3 * k, .12 + .32 * k
        b.box(ID, -.7, .7, y, y + .3, 0, z, "trimc", "#7d8f7c")
        for i in range(4):
            x = -.52 + .347 * i
            rond(b, x, y + .15, z, ((.075, 0), (.11, .24), (.105, .24), (.075, .02)), "glossc", rng.choice(("#b9bec2", "#c98a5a", "#e8e0cc", "#4f7a8a")), 18)
            commerce.bouquet(b, rng, x, y + .15, z + .16, .14, rng.uniform(.26, .4), 15)
    return b


def podium(genre):
    """Étalage bas derrière une vitrine de 2 m : on voit la salle par-dessus."""
    b, rng = MeshBuf(), random.Random(480 + genre)
    b.box(ID, -.95, .95, 0, .55, 0, .5, "trimc", {5: "#7d8f7c", 7: "#e9e2d2", 3: "#e8dfc8", 2: "#f0ede6"}.get(genre, BOIS2))
    for i in range(4):
        x = -.69 + .46 * i
        if genre == 1:
            bouteilles(b, x - .16, x + .16, .3, .5, rng)
        elif genre == 2 and i in (0, 2):
            modules.painting(b, Frame((x + .2, .3, .86)), .6, .62, rng)
        elif genre == 3:
            rond(b, x, .28, .5, ((.06, 0), (.008, .02), (.008, .22 + .1 * (i % 2)), (.04, .24 + .1 * (i % 2))), LAITON, (1, 1, 1), 12)
            chapeau(b, x, .28, .66 + .1 * (i % 2), rng)
        elif genre == 5:
            rond(b, x, .28, .5, ((.08, 0), (.11, .22), (.105, .22)), "glossc", rng.choice(("#b9bec2", "#c98a5a", "#4f7a8a")), 18)
            commerce.bouquet(b, rng, x, .28, .66, .13, .3, 16)
        elif genre == 7:
            rond(b, x, .28, .5, ((.07, 0), (.02, .03), (.02, .16), (.16, .17), (.165, .185), (0, .186)), "glossc", "#f4f1ea", 24)
            c = ("#f0d2d8", "#6b3f24", "#f5efe0", "#cfe0c4")[i]
            rond(b, x, .28, .686, ((.12, 0), (.12, .09), (.0, .092)), "glossc", c, 26)
            for q in range(12):
                commerce.ball(b, x + .1 * math.cos(TAU * q / 12), .28 + .1 * math.sin(TAU * q / 12), .785, .013, "glossc", "#b3173a" if q % 2 else "#fbf6ea", 7, 4)
        elif genre == 0:
            for q in range(3):
                bougie(b, x - .1 + .1 * q, .2 + .1 * (q % 2), .5, rng.uniform(.1, .26), rng.choice(("#efe6cf", "#7a1f2b", "#3d1c52")), .028)
            if i % 2:
                b.box(ID, x - .17, x + .17, .42, .45, .5, 1.05, "clothc", "#2a1230")
                masque(b, x, .72, rng, .42)
        elif genre == 6:
            for q in range(3):
                c = rng.choice(RELIURES + ("#e0b13a", "#c8402f"))
                b.box(Frame((x - .13 + .13 * q, .22 + .08 * (q % 2), .5), (.98, .2)), -.055, .055, 0, .03, 0, rng.uniform(.19, .27), "clothc", c)
            for q in range(4):
                b.box(ID, x - .1, x + .1, .38, .52, .5 + .03 * q, .528 + .03 * q, "clothc", shade(rng.choice(RELIURES), .9))
        elif genre == 9:
            c = rng.choice(("#2f5fa0", "#e8e2d4", "#7a2a24", "#2f7a5a"))
            rond(b, x, .28, .5, ((.05, 0), (.06, .01), (.05, .03), (.095, .17), (.05, .28), (.07, .33), (0, .32)) if i % 2 else ((.09, 0), (.085, .02), (.02, .05), (.018, .3), (.04, .32), (0, .325)), "glossc" if i % 2 else LAITON, c if i % 2 else (1, 1, 1), 24)
            if i % 2 == 0:
                bougie(b, x, .28, .82, .16)
        elif genre == 8:
            pochette(b, Frame((x, .34, .5)), 0, .01 + .08 * (i % 2), rng)
            b.box(ID, x - .1, x + .1, .34, .36, .5, .6, "trimc", BOIS)
    return b


MEUBLES = {"com_comptoir": comptoir, "com_comptoir_clair": lambda: comptoir("#efe9dc", "#b9c8bc"), "com_caisse": caisse, "com_tabouret": tabouret, "com_lampe": lampe_pendue,
           "com_lampe_creme": lambda: lampe_pendue(.7, "#efe6cf"), "com_ventilateur": ventilateur, "com_miroir": miroir, "com_banc": banc, "com_platine": platine,
           "com_piano": piano, "com_ardoise": ardoise, "com_neon_jazz": lambda: enseigne("JAZZ", "#ff5a2a"), "com_neon_vinyl": lambda: enseigne("VINYL", "#40a0ff"),
           "com_etabli_fleurs": etabli_fleurs, **{f"com_arriere_bar{v}": (lambda v=v: arriere_bar(v)) for v in range(3)},
           **{f"com_rayon_chapeaux{v}": (lambda v=v: rayon_chapeaux(v)) for v in range(3)}, **{f"com_table_chapeaux{v}": (lambda v=v: table_chapeaux(v)) for v in range(2)},
           **{f"com_tableau{v}": (lambda v=v: tableau(v)) for v in range(8)}, **{f"com_socle{v}": (lambda v=v: socle(v)) for v in range(2)},
           **{f"com_pochettes{v}": (lambda v=v: mur_pochettes(v)) for v in range(3)}, **{f"com_bac_vinyles{v}": (lambda v=v: bac_vinyles(v)) for v in range(3)},
           **{f"com_vitrine_gateaux{v}": (lambda v=v: vitrine_gateaux(v)) for v in range(2)}, **{f"com_gradins_fleurs{v}": (lambda v=v: gradins_fleurs(v)) for v in range(3)},
           **{f"com_podium{g}": (lambda g=g: podium(g)) for g in GENRES}}
SOLIDES = ("comptoir", "arriere_bar", "rayon", "table_chapeaux", "miroir", "banc", "platine", "piano", "socle", "bac_vinyles", "vitrine", "etabli", "gradins", "podium", "tabouret")


# ------------------------------------------------------------------ meubles d'appartement
def coussin(b, F, s0, s1, d0, d1, z0, z1, mat, col, r=.045):
    """Bloc rembourré : arêtes hautes et bords adoucis par deux chanfreins."""
    for (a, e), (c, f) in zip(((0, 0), (0, .7), (.35, .92), (1, 1)), ((0, .7), (.35, .92), (1, 1))):
        P = lambda k, z: [F.p(s0 + r * k, d0 + r * k, z), F.p(s1 - r * k, d0 + r * k, z), F.p(s1 - r * k, d1 - r * k, z), F.p(s0 + r * k, d1 - r * k, z)]
        lo, hi = P(a, z0 + (z1 - z0) * e), P(c, z0 + (z1 - z0) * f)
        for k in range(4):
            b.face([lo[k], lo[(k + 1) % 4], hi[(k + 1) % 4], hi[k]], mat, col, smooth=True)
    b.face([F.p(s0 + r, d0 + r, z1), F.p(s1 - r, d0 + r, z1), F.p(s1 - r, d1 - r, z1), F.p(s0 + r, d1 - r, z1)], mat, col, smooth=True)


def canape(col, larg=2.05):
    b, h = MeshBuf(), larg / 2
    b.box(ID, -h + .06, h - .06, .08, .86, .14, .3, "clothc", shade(col, .8))
    n = 3 if larg > 1.5 else 1
    w = (larg - .4) / n
    for k in range(n):
        F = Frame((-h + .2 + w * (k + .5), 0, 0))
        coussin(b, F, -w / 2 + .005, w / 2 - .005, .02, .68, .3, .47, "clothc", col)
        P0 = len(b.v)
        coussin(b, F, -w / 2 + .005, w / 2 - .005, .6, .8, .46, .84, "clothc", shade(col, 1.06), .06)
        b.v[P0:] = [(x, y + (z - .46) * .18, z) for x, y, z in b.v[P0:]]
    b.box(ID, -h + .03, h - .03, .8, .9, .14, .78, "clothc", shade(col, .85))
    for s in (-h, h - .2):
        coussin(b, ID, s, s + .2, .02, .9, .14, .62, "clothc", shade(col, .92), .05)
    for x in (-h + .1, h - .14):
        for y in (.1, .8):
            b.box(ID, x, x + .04, y, y + .04, 0, .14, "trimc", BOIS)
    if n > 1:
        for x, c in ((-h + .4, "#c98a3a"), (h - .42, "#efe6cf")):
            coussin(b, Frame((x, .36, .47), (.96, .28)), -.2, .2, -.05, .1, 0, .38, "clothc", c, .05)
    return b


def table_basse():
    b = MeshBuf()
    b.box(ID, -.55, .55, -.3, .3, .38, .42, "trimc", BOIS2)
    b.box(ID, -.5, .5, -.26, .26, .14, .16, "trimc", BOIS2)
    for s in (-.53, .48):
        for d in (-.28, .23):
            b.box(ID, s, s + .05, d, d + .05, 0, .38, "trimc", BOIS)
    for k, (c, w) in enumerate((("#2f5fa0", .28), ("#e9e2d0", .25), ("#8c2f39", .22))):
        b.box(Frame((-.2, 0, .42 + .03 * k), (math.cos(.1 * k), math.sin(.1 * k))), -w / 2, w / 2, -.1, .1, 0, .028, "glossc", c)
    rond(b, .28, .05, .42, ((.05, 0), (.07, .08), (.045, .16), (.05, .18)), "glossc", "#e8e2d4", 18)
    commerce.bouquet(b, random.Random(9), .28, .05, .57, .08, .2, 10)
    return b


def tapis(v):
    b = MeshBuf()
    c0, c1, c2 = (("#7a2a24", "#d9c79a", "#22304a"), ("#31505a", "#e2d3ac", "#a5563a"))[v]
    for k, (m, c) in enumerate(((0, c0), (.08, c1), (.13, c0), (.32, c2), (.36, c0))):
        b.box(ID, -1.3 + m, 1.3 - m, -.9 + m, .9 - m, 0, .008 + .0012 * k, "clothc", c)
    for i in range(9):
        for j in range(5):
            x, y = -.8 + .2 * i, -.4 + .2 * j
            b.face([(x + a * .07, y + e * .07, .0145) for a, e in ((0, -1), (1, 0), (0, 1), (-1, 0))], "clothc", c1 if (i + j) % 2 else c2)
    for s in (-1, 1):
        for q in range(60):
            y = -.88 + 1.76 * q / 59
            b.box(ID, *sorted((s * 1.3, s * 1.36)), y - .006, y + .006, 0, .004, "clothc", "#e2d9c0")
    return b


def bibliotheque(v):
    b, rng = MeshBuf(), random.Random(500 + v)
    b.box(ID, -.55, .55, .28, .3, 0, 2.2, "trimc", shade(BOIS2, .8))
    for s in (-.55, .52):
        b.box(ID, s, s + .03, 0, .3, 0, 2.2, "trimc", BOIS2)
    for k in range(7):
        z = .06 + .355 * k
        b.box(ID, -.52, .52, 0, .28, z - .02, z, "trimc", BOIS2)
        if k == 6:
            break
        x = -.51
        while x < .48:
            if rng.random() < .12:
                rond(b, x + .08, .14, z, ((.04, 0), (.065, .07), (.03, .15), (.035, .17)), "glossc", rng.choice(("#2f5fa0", "#e8e2d4", "#c98a5a")), 16)
                x += .19
                continue
            for _ in range(rng.randint(4, 10)):
                t, h = rng.uniform(.016, .042), rng.uniform(.18, .3)
                if x + t > .515:
                    x = 9
                    break
                b.box(ID, x, x + t, .05, .05 + rng.uniform(.14, .19), z, z + h, "clothc", shade(rng.choice(commerce.GAY + ("#5a3a26", "#23332c", "#1d2b44", "#d8cfb8")), .65))
                x += t + .0015
            x += rng.uniform(.0, .06)
    return b


def cuisine():
    """Bloc cuisine de 3 m : meubles bas et hauts, évier, cuisinière, réfrigérateur."""
    b, c = MeshBuf(), "#7d8f86"
    b.box(ID, -1.5, .84, .06, .6, .1, .88, "trimc", c)
    b.box(ID, -1.5, .84, .1, .6, 0, .1, "trimc", "#2a2a28")
    b.box(ID, -1.52, -.02, 0, .62, .88, .92, "glossc", "#e6e0d2")
    b.box(ID, .6, .86, 0, .62, .88, .92, "glossc", "#e6e0d2")
    for x0, x1 in ((-1.5, -1.0), (-1.0, -.5), (-.5, -.02), (.6, .84)):
        cadre(b, Frame((0, .06, 0)), x0 + .015, x1 - .015, .13, .68, "trimc", shade(c, 1.1), .05)
        b.box(ID, x0 + .015, x1 - .015, .042, .06, .71, .86, "trimc", shade(c, 1.1))
        rond(b, (x0 + x1) / 2, .02, .775, ((0, 0), (.014, .005), (.014, .02), (0, .025)), LAITON, (1, 1, 1), 10)
    b.box(ID, -1.05, -.5, .12, .5, .9, .922, "alloy")                                  # évier
    b.box(ID, -1.02, -.53, .15, .47, .915, .924, "glossc", "#4a4d50")
    b.tube([(-.78, .54, .92), (-.78, .54, 1.18), (-.78, .46, 1.24), (-.78, .36, 1.18)], .012, "alloy", n=8, smooth=True)
    b.box(ID, -.01, .59, .02, .62, .04, .91, "glossc", "#ece9e2")                     # cuisinière
    b.box(ID, .05, .53, .0, .02, .2, .62, "glossc", "#17181a")
    b.tube([(.06, -.03, .69), (.52, -.03, .69)], .011, "alloy", n=8, smooth=True)
    b.box(ID, -.01, .59, .56, .62, .91, 1.08, "glossc", "#ece9e2")
    for i in range(2):
        for j in range(2):
            rond(b, .14 + .3 * i, .18 + .24 * j, .91, ((.095, 0), (.095, .018), (.05, .02), (0, .02)), "glossc", "#141414", 20)
    for k in range(5):
        F = Frame((.05 + .12 * k, .02, .78))
        b.box(F, -.018, .018, -.025, 0, -.018, .018, "glossc", "#1a1a1c")
    rond(b, .14, .42, .93, ((.09, 0), (.1, .12), (.095, .12), (.0, .11)), "glossc", "#b3452c", 24)
    b.box(ID, .88, 1.5, .0, .66, .02, 1.75, "glossc", "#dfe6df")                      # réfrigérateur
    b.box(ID, .88, 1.5, -.006, .0, 1.2, 1.206, "glossc", "#3a3d3a")
    for z0, z1 in ((.75, 1.12), (1.26, 1.52)):
        b.tube([(.95, -.04, z0), (.95, -.04, z1)], .012, "alloy", n=8, smooth=True)
    for i, h in enumerate("#b3173a #e8c65a #2f5fa0".split()):
        b.box(ID, 1.08 + .12 * i, 1.16 + .12 * i, -.004, 0, 1.36 + .03 * i, 1.45 + .03 * i, "clothc", h)
    for k in range(20):                                                                # crédence de carreaux
        for j in range(4):
            b.box(ID, -1.5 + .12 * k + .002, -1.5 + .12 * (k + 1) - .002, .612, .62, .94 + .12 * j, 1.056 + .12 * j, "glossc", shade("#f0ede4", .9 + .1 * ((k * 7 + j * 3) % 5) / 4))
    for x0 in (-1.5, -.92):                                                            # meubles hauts
        b.box(ID, x0, x0 + .56, .28, .62, 1.5, 2.25, "trimc", c)
        for q in (0, .28):
            cadre(b, Frame((0, .28, 0)), x0 + q + .01, x0 + q + .27, 1.52, 2.23, "trimc", shade(c, 1.1), .045)
    b.box(ID, -.3, .84, .34, .62, 1.62, 1.65, "trimc", BOIS2)
    for i in range(7):
        rond(b, -.2 + .155 * i, .48, 1.65, ((.04, 0), (.055, .05), (.05, .11 + .03 * (i % 3))), "glossc", ("#e8e2d4", "#c98a5a", "#4f7a8a")[i % 3], 18)
    bouteilles(b, -1.45, -1.1, .5, .92, random.Random(4), .1)
    return b


def table_repas():
    b = MeshBuf()
    b.box(ID, -.7, .7, -.42, .42, .72, .76, "trimc", BOIS2)
    b.box(ID, -.62, .62, -.35, .35, .63, .72, "trimc", BOIS)
    for s in (-.64, .56):
        for d in (-.37, .29):
            rond(b, s + .04, d + .04, 0, ((.02, 0), (.035, .3), (.025, .4), (.045, .5), (.045, .72)), "trimc", BOIS, 14)
    rond(b, 0, 0, .76, ((.06, 0), (.15, .05), (.17, .08), (.16, .075), (.0, .02)), "glossc", "#efeae0", 28)
    for q in range(7):
        a = q * 2.4
        commerce.ball(b, .07 * math.cos(a), .07 * math.sin(a), .845 + .02 * (q % 2), .036, "glossc", ("#d9793a", "#b3173a", "#c9b23a")[q % 3], 12, 8)
    return b


def chaise_bois():
    """Chaise paillée à barreaux. Origine au sol, le siège regarde vers -y."""
    b = MeshBuf()
    for s in (-.2, .2):
        b.tube([(s, -.2, 0), (s, -.2, .46)], .017, "trimc", BOIS2, n=8, smooth=True)
        b.tube([(s, .19, 0), (s, .19, .46), (s * .95, .25, .98)], .017, "trimc", BOIS2, n=8, smooth=True)
        for z in (.15, .3):
            b.tube([(s, -.2, z), (s, .19, z)], .009, "trimc", BOIS2, n=6)
    for z in (.18, .33):
        b.tube([(-.2, -.2, z), (.2, -.2, z)], .009, "trimc", BOIS2, n=6)
    for k in range(3):
        z = .6 + .15 * k
        y = .19 + (z - .46) * .115
        b.box(ID, -.19, .19, y - .008, y + .008, z, z + .06, "trimc", BOIS2)
    coussin(b, ID, -.215, .215, -.215, .205, .435, .475, "clothc", "#c2a76a", .02)
    return b


def lit(col):
    b = MeshBuf()
    for x in (-.84, .78):
        rond(b, x + .03, 2.02, 0, ((.035, 0), (.035, 1.1), (.05, 1.16), (0, 1.22)), "trimc", BOIS, 14)
        rond(b, x + .03, .03, 0, ((.035, 0), (.035, .6), (.05, .66), (0, .72)), "trimc", BOIS, 14)
    b.box(ID, -.8, .8, 2., 2.04, .3, 1.08, "trimc", BOIS)
    b.box(ID, -.8, .8, .01, .05, .2, .55, "trimc", BOIS)
    b.box(ID, -.8, .8, .05, 2., .2, .34, "trimc", BOIS)
    coussin(b, ID, -.8, .8, .06, 2., .34, .56, "clothc", "#f0ece2", .05)
    coussin(b, ID, -.86, .86, .05, 1.45, .3, .61, "clothc", col, .06)
    b.box(ID, -.86, .86, 1.3, 1.5, .56, .625, "clothc", "#f4f0e6")
    for s in (-.4, .4):
        coussin(b, Frame((s, 0, 0)), -.33, .33, 1.52, 1.94, .55, .72, "clothc", "#f6f3ea", .09)
    return b


def chevet():
    b = MeshBuf()
    b.box(ID, -.22, .22, 0, .38, .1, .55, "trimc", BOIS2)
    for z in (.14, .35):
        b.box(ID, -.2, .2, -.012, 0, z, z + .17, "trimc", shade(BOIS2, 1.15))
        rond(b, 0, -.035, z + .075, ((0, 0), (.014, .005), (.014, .02), (0, .025)), LAITON, (1, 1, 1), 10)
    rond(b, 0, .2, .55, ((.07, 0), (.05, .03), (.075, .14), (.03, .24), (.012, .3)), "glossc", "#4f7a8a", 20)
    rond(b, 0, .2, .84, ((.16, 0), (.1, .2)), "lampglass", (1, 1, 1), 24)
    return b


def armoire():
    b = MeshBuf()
    b.box(ID, -.65, .65, .0, .58, .12, 2.1, "trimc", BOIS2)
    for s in (-.325, .325):
        F = Frame((s, 0, 0))
        cadre(b, F, -.31, .31, .18, 2.02, "trimc", shade(BOIS2, 1.12), .07, .022)
        cadre(b, F, -.22, .22, 1.1, 1.92, "trimc", BOIS, .025, .012)
        cadre(b, F, -.22, .22, .28, 1., "trimc", BOIS, .025, .012)
    for s in (-.05, .05):
        b.tube([(s, -.04, 1.), (s, -.04, 1.1)], .008, LAITON, n=8, smooth=True)
    moulure(b, Frame((-.7, 0, 0)), 1.4, 2.1, ((0, 0), (.02, .03), (.07, .08), (.07, .12), (-.58, .12)), "trimc", BOIS2)
    for s in (-.62, .54):
        for d in (.02, .48):
            b.box(ID, s, s + .08, d, d + .08, 0, .12, "trimc", BOIS)
    return b


def cheminee():
    """Cheminée créole : manteau peint, âtre de brique, glace dorée."""
    b, c = MeshBuf(), "#efe9dc"
    for s in (-.75, .52):
        b.box(ID, s, s + .23, 0, .3, .02, 1.12, "trimc", c)
        cadre(b, Frame((0, 0, 0)), s + .03, s + .2, .22, 1.04, "trimc", shade(c, .95), .025)
        b.box(ID, s - .02, s + .25, -.02, .3, .02, .18, "trimc", c)
    b.box(ID, -.52, .52, 0, .3, .88, 1.12, "trimc", c)
    b.box(ID, -.85, .85, -.1, .3, 1.12, 1.17, "trimc", c)
    b.box(ID, -.52, .52, .27, .3, .02, .88, "brick", "#6a4436")
    for s in (-.52, .5):
        b.box(ID, s, s + .02, .02, .28, .02, .88, "brick", "#5a3a2e")
    b.box(ID, -.85, .85, -.42, .3, .0, .035, "slate")
    for k in range(3):
        b.tube([(-.26, .1 + .05 * k, .1 + .05 * (k % 2)), (.26, .13 + .04 * k, .1 + .05 * (k % 2))], .04, "clothc", "#5a4330", n=9, smooth=True)
    cadre(b, Frame((0, .3, 0)), -.5, .5, 1.3, 2.25, "gold", (1, 1, 1), .07, .04)
    b.box(ID, -.44, .44, .285, .3, 1.36, 2.19, "reflecteur")
    for s in (-.65, .65):
        rond(b, s, .1, 1.17, ((.05, 0), (.012, .02), (.012, .16), (.03, .18), (.012, .19), (.012, .36), (0, .36)), LAITON, (1, 1, 1), 14)
    return b


def lampadaire():
    b = MeshBuf()
    rond(b, 0, 0, 0, ((.14, 0), (.13, .025), (.012, .04), (.012, 1.5)), LAITON, (1, 1, 1), 22)
    rond(b, 0, 0, 1.4, ((.22, 0), (.14, .28)), "lampglass", (1, 1, 1), 28)
    return b


def plafonnier():
    b = MeshBuf()
    rond(b, 0, 0, -.13, ((0, 0), (.1, .015), (.17, .06), (.19, .11), (.2, .13)), "lampglass", (1, 1, 1), 28)
    rond(b, 0, 0, -.03, ((.205, 0), (.205, .03)), LAITON, (1, 1, 1), 28)
    return b


def baignoire():
    b, n = MeshBuf(), 32
    def P(k, r, z):
        a = TAU * k / n
        return (r * .37 * math.cos(a), .82 + (r * .82) * math.sin(a), z)
    prof = ((.62, .16), (.86, .24), (.96, .42), (1., .6), (1.04, .62), (1.0, .64), (.93, .6), (.86, .36), (.6, .24), (0, .23))
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        for k in range(n):
            q = [P(k, r0, z0), P(k + 1, r0, z0), P(k + 1, max(r1, .001), z1), P(k, max(r1, .001), z1)]
            b.face(q, "glossc", "#f4f2ec", smooth=True)
    for x in (-.2, .2):
        for y in (.3, 1.34):
            b.tube([(x, y, .22), (x * 1.3, y, .1), (x * 1.25, y, 0)], .022, LAITON, n=8, smooth=True)
    b.tube([(0, 1.72, 0), (0, 1.72, .8), (0, 1.6, .86), (0, 1.5, .8)], .013, LAITON, n=8, smooth=True)
    return b


def lavabo():
    b = MeshBuf()
    b.box(ID, -.4, .4, .04, .48, .08, .8, "trimc", "#dfe6e2")
    for s in (-.2, .2):
        cadre(b, Frame((s, .04, 0)), -.18, .18, .12, .76, "trimc", "#d2dcd7", .045)
    b.box(ID, -.43, .43, 0, .5, .8, .84, "stone_smooth")
    rond(b, 0, .24, .84, ((.14, 0), (.19, .07), (.18, .07), (.1, .01), (0, .008)), "glossc", "#f6f4ee", 28)
    b.tube([(0, .44, .84), (0, .44, 1.0), (0, .3, 1.0)], .012, LAITON, n=8, smooth=True)
    cadre(b, Frame((0, .5, 0)), -.32, .32, 1.15, 1.95, "trimc", BOIS2, .04, .03)
    b.box(ID, -.29, .29, .49, .5, 1.18, 1.92, "reflecteur")
    return b


def wc():
    b = MeshBuf()
    b.box(ID, -.2, .2, .5, .68, .4, .8, "glossc", "#f6f4ee")
    b.box(ID, -.21, .21, .49, .69, .8, .83, "glossc", "#f6f4ee")
    k = len(b.v)
    rond(b, 0, 0, 0, ((.11, 0), (.1, .15), (.17, .36), (.19, .4), (.19, .43), (0, .435)), "glossc", "#f6f4ee", 26)
    b.v[k:] = [(x, .26 + y * 1.3, z) for x, y, z in b.v[k:]]
    return b


def rideaux(col, w=1.15, h=2.75):
    """Tringle et deux pans plissés de part et d'autre d'une porte-fenêtre. Origine au sol, au milieu, contre le mur ; la salle est vers -y."""
    b = MeshBuf()
    b.tube([(-w / 2 - .4, -.09, h + .16), (w / 2 + .4, -.09, h + .16)], .013, LAITON, n=8, smooth=True)
    for s in (-1, 1):
        n = 36
        for q in range(n):
            f = lambda k, z: (s * (w / 2 - .06 + .4 * k / n * (1 - .12 * math.sin(math.pi * min(1, z / 1.6)))), -.09 - .035 * math.sin(k * 1.35) - .008 * math.sin(k * .5), z)
            for z0, z1 in ((.04, .8), (.8, 1.7), (1.7, h + .14)):
                b.face([f(q, z0), f(q + 1, z0), f(q + 1, z1), f(q, z1)], "clothc", col, smooth=True)
    return b


MEUBLES.update({"app_canape0": lambda: canape("#3f5f58"), "app_canape1": lambda: canape("#8a4a34"), "app_fauteuil": lambda: canape("#b58a4a", .95), "app_table_basse": table_basse, "app_tapis0": lambda: tapis(0),
                "app_tapis1": lambda: tapis(1), "app_bibliotheque0": lambda: bibliotheque(0), "app_bibliotheque1": lambda: bibliotheque(1), "app_cuisine": cuisine, "app_table": table_repas,
                "app_chaise": chaise_bois, "app_lit0": lambda: lit("#5d7486"), "app_lit1": lambda: lit("#a5563a"), "app_chevet": chevet, "app_armoire": armoire, "app_cheminee": cheminee,
                "app_lampadaire": lampadaire, "app_plafonnier": plafonnier, "app_baignoire": baignoire, "app_lavabo": lavabo, "app_wc": wc,
                "app_rideaux0": lambda: rideaux("#a8763e"), "app_rideaux1": lambda: rideaux("#7d8f86")})
SOLIDES += ("app_canape", "app_fauteuil", "app_table", "app_bibliotheque", "app_cuisine", "app_chaise", "app_lit", "app_chevet", "app_armoire", "app_cheminee", "app_baignoire", "app_lavabo", "app_wc")

# ------------------------------------------------------------------ librairie, curiosités, antiquités, mobilier commun
RELIURES = ("#5a3a26", "#23332c", "#1d2b44", "#7a2a24", "#c9b78c", "#3a2a3f", "#8a6a3a", "#d8cfb8", "#2f5a5a", "#a5563a")


def livres(b, rng, x0, x1, y, z, hmax, prof=.17):
    """Rangée de livres serrés, dos vers -y, avec quelques-uns couchés."""
    x = x0
    while x < x1 - .02:
        c = rng.choice(RELIURES)
        if rng.random() < .08 and x + .24 < x1:
            for k in range(rng.randint(2, 5)):
                b.box(ID, x, x + .22, y, y + prof, z + .032 * k, z + .032 * k + .03, "clothc", shade(rng.choice(RELIURES), rng.uniform(.6, 1.)))
            x += .24
            continue
        for _ in range(rng.randint(2, 7)):                       # une série de même reliure
            t, h = rng.uniform(.018, .04), min(hmax, rng.uniform(.2, .29))
            if x + t > x1:
                return
            b.box(ID, x, x + t, y + rng.uniform(0, .02), y + prof, z, z + h, "clothc", shade(c, rng.uniform(.6, .95)))
            if t > .028:
                b.box(ID, x + .003, x + t - .003, y - .001, y + .02, z + h * .72, z + h * .76, "gold")
            x += t + .001


def mur_livres(v):
    """Bibliothèque de librairie, 1,2 m sur 2,7 m : soubassement à portes, six rangs, corniche."""
    b, rng = MeshBuf(), random.Random(600 + v)
    b.box(ID, -.6, .6, .36, .38, 0, 2.6, "trimc", shade(BOIS2, .7))
    b.box(ID, -.6, .6, .0, .38, 0, .62, "trimc", BOIS2)
    for s in (-.3, .3):
        cadre(b, Frame((s, 0, 0)), -.27, .27, .1, .56, "trimc", shade(BOIS2, 1.2), .05)
        rond(b, s + (.2 if s < 0 else -.2), -.03, .34, ((0, 0), (.014, .006), (.014, .02), (0, .026)), LAITON, (1, 1, 1), 10)
    b.box(ID, -.62, .62, -.04, .38, .62, .66, "trimc", shade(BOIS2, 1.1))
    for s in (-.6, .56):
        b.box(ID, s, s + .04, .06, .38, .66, 2.55, "trimc", BOIS2)
    for k in range(6):
        z = .66 + .315 * k
        if k:
            b.box(ID, -.56, .56, .08, .37, z - .022, z, "trimc", BOIS2)
        livres(b, rng, -.55, .55, .1, z, .285)
    b.box(ID, -.6, .6, .04, .38, 2.55, 2.62, "trimc", BOIS2)
    moulure(b, Frame((-.62, .04, 0)), 1.24, 2.6, ((0, 0), (.03, .02), (.05, .08), (-.34, .08)), "trimc", BOIS2)
    return b


def table_livres(v):
    """Table de libraire : piles et livres debout."""
    b, rng = MeshBuf(), random.Random(620 + v)
    b.box(ID, -.8, .8, -.45, .45, .74, .79, "trimc", BOIS2)
    b.box(ID, -.74, .74, -.39, .39, .64, .74, "trimc", BOIS)
    b.box(ID, -.72, .72, -.37, .37, .16, .19, "trimc", BOIS2)
    for x in (-.74, .68):
        for y in (-.39, .33):
            b.box(ID, x, x + .06, y, y + .06, 0, .64, "trimc", BOIS)
    for i in range(7):
        for j in range(3):
            c, n = rng.choice(RELIURES + ("#e0b13a", "#c8402f", "#98b0b8")), rng.randint(2, 7)
            x, y = -.68 + .225 * i, -.29 + .29 * j
            for k in range(n):
                a = rng.uniform(-.04, .04)
                b.box(Frame((x, y, .79 + .024 * k), (math.cos(a), math.sin(a))), -.075, .075, -.11, .11, 0, .023, "clothc", shade(c, .95 if k % 2 else .85))
            b.box(Frame((x, y, .79 + .024 * n)), -.05, .05, .02, .06, 0, .001, "clothc", "#efe6cf")
    for i in range(9):
        b.box(ID, -.6 + .06 * i, -.555 + .06 * i, -.3, .3, .19, .19 + rng.uniform(.2, .3), "clothc", shade(rng.choice(RELIURES), .8))
    return b


def echelle():
    """Échelle de bibliothèque appuyée au rayonnage."""
    b = MeshBuf()
    for x in (-.22, .22):
        b.tube([(x, -.42, .05), (x, .02, 2.5)], .022, "trimc", BOIS, n=6)
        rond(b, x, -.43, 0, ((.0, 0), (.04, .02), (.04, .05), (0, .07)), "iron", (1, 1, 1), 12)
    for k in range(8):
        t = (k + 1) / 9
        b.box(ID, -.22, .22, -.42 + .44 * t - .05, -.42 + .44 * t + .05, .05 + 2.45 * t, .075 + 2.45 * t, "trimc", BOIS2)
    return b


def masque(b, x, z, rng, d=.0):
    """Masque de carnaval à plumes, accroché au plan y = d (face vers -y)."""
    c = rng.choice(("#6d2a8c", "#c99a2e", "#1f7a4c", "#a8325a", "#1d4f86", "#efe6cf", "#15130f"))
    c2 = rng.choice(("#c99a2e", "#1f7a4c", "#6d2a8c", "#efe6cf"))
    n = rng.randint(9, 13)
    for k in range(n):
        a = math.pi * (.1 + .8 * k / (n - 1))
        l, w = rng.uniform(.17, .26), .022
        px, pz = x + .07 * math.cos(a), z + .03 + .05 * math.sin(a)
        ux, uz = math.cos(a), math.sin(a)
        P = [(px - uz * w * t, d - .01 - .03 * s_, pz + ux * w * t) for t, s_ in ((-.4, 0), (.4, 0))]
        m = [(px + ux * l * .6 + uz * w, d - .045, pz + uz * l * .6 - ux * w), (px + ux * l, d - .03, pz + uz * l), (px + ux * l * .6 - uz * w, d - .045, pz + uz * l * .6 + ux * w)]
        b.face([P[1], P[0]] + m[::-1] if ux < 9 else P + m, "clothc", shade(c if k % 2 else c2, rng.uniform(.7, 1.05)))
        b.face(([P[1], P[0]] + m[::-1])[::-1], "clothc", shade(c if k % 2 else c2, .6))
    G = 10
    for i in range(G):                                          # loup bombé, percé de deux yeux
        for j in range(4):
            def pt(i_, j_):
                u, w_ = -1 + 2 * i_ / G, -1 + 2 * j_ / 4
                return x + .1 * u, d - .055 * (1 - u * u * .8) * (1 - .5 * w_ * w_) - .012, z + .045 * w_ * (1 - .35 * u * u) + .018 * abs(u)
            oeil = j in (1, 2) and i in (2, 3, 6, 7)
            b.face([pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)], "glossc", "#0d0b0a" if oeil else c, smooth=not oeil)
    for k in range(9):
        u = -1 + 2 * k / 8
        rond(b, x + .1 * u, d - .055 * (1 - u * u * .8) - .012, z + .048 * (1 - .35 * u * u) + .018 * abs(u) - .006, ((0, 0), (.006, .004), (.006, .009), (0, .013)), LAITON, (1, 1, 1), 6)


def mur_masques(v):
    """Panneau de velours d'un mètre vingt couvert de masques."""
    b, rng = MeshBuf(), random.Random(640 + v)
    b.box(ID, -.58, .58, -.02, 0, .95, 2.75, "clothc", ("#2a1230", "#14251c", "#30100f")[v % 3])
    cadre(b, ID, -.6, .6, .93, 2.77, LAITON, (1, 1, 1), .035, .035)
    for i in range(3):
        for j in range(4):
            masque(b, -.37 + .37 * i + rng.uniform(-.02, .02), 1.12 + .42 * j + (.05 if i == 1 else 0), rng, -.02)
    return b


def bougie(b, x, y, z, h, c="#efe6cf", r=.02):
    rond(b, x, y, z, ((r, 0), (r, h), (r * .5, h + .004), (0, h - .002)), "clothc", c, 12)
    rond(b, x, y, z + h, ((0, 0), (.0055, .012), (.003, .03), (0, .042)), "neon", (1., .62, .22), 8)


def rayon_curiosites(v):
    """Rayonnage sombre : bougies, fioles, boules de verre, boîtes, statuettes."""
    b, rng = MeshBuf(), random.Random(660 + v)
    bois = "#2a1a24"
    b.box(ID, -.6, .6, .36, .38, 0, 2.5, "trimc", shade(bois, .7))
    for s in (-.6, .565):
        b.box(ID, s, s + .035, 0, .38, 0, 2.5, "trimc", bois)
    b.box(ID, -.565, .565, .02, .38, 0, .5, "trimc", bois)
    for s in (-.28, .28):
        cadre(b, Frame((s, .02, 0)), -.26, .26, .07, .45, "trimc", shade(bois, 1.5), .04)
    for k in range(5):
        z = .5 + .4 * k
        b.box(ID, -.565, .565, 0, .37, z, z + .025, "trimc", bois)
        x = -.5
        while x < .5:
            t, y = rng.random(), rng.uniform(.12, .22)
            if t < .3:
                bougie(b, x, y, z + .025, rng.uniform(.08, .2), rng.choice(("#efe6cf", "#7a1f2b", "#3d1c52", "#1f3b30")), rng.uniform(.02, .032))
                x += .09
            elif t < .6:
                c = rng.choice(("#2f7a5a", "#7a4a1a", "#2f5fa0", "#8c2f5a", "#c99a2e"))
                r_, h = rng.uniform(.028, .045), rng.uniform(.09, .16)
                rond(b, x, y, z + .025, ((0, 0), (r_, .004), (r_, h * .65), (r_ * .35, h * .85), (r_ * .35, h), (0, h)), "glossc", c, 16)
                rond(b, x, y, z + .025 + h, ((r_ * .3, 0), (r_ * .34, .02), (0, .024)), "clothc", "#b58a5a", 10)
                x += .11
            elif t < .75:
                rond(b, x + .03, y, z + .025, ((.05, 0), (.045, .02), (.02, .04)), LAITON, (1, 1, 1), 16)
                rond(b, x + .03, y, z + .05, tuple((.062 * math.sin(math.pi * q / 8), .062 - .062 * math.cos(math.pi * q / 8)) for q in range(9)), "glossc", rng.choice(("#9fb8d8", "#c8a8d8", "#e6e2ee")), 20)
                x += .17
            elif t < .9:
                b.box(ID, x, x + .15, y - .06, y + .08, z + .025, z + .12, "trimc", rng.choice(("#5b3a22", "#1f3b30", "#6d1f1d")))
                b.box(ID, x - .004, x + .154, y - .064, y + .084, z + .085, z + .092, "gold")
                x += .2
            else:
                livres(b, rng, x, min(x + .2, .55), .1, z + .025, .24)
                x += .22
    moulure(b, Frame((-.62, .0, 0)), 1.24, 2.5, ((0, 0), (.03, .03), (.05, .09), (-.36, .09)), "trimc", bois)
    return b


def table_voyance():
    """Guéridon drapé de velours : boule de cristal, cartes, bougies."""
    b, N = MeshBuf(), 48
    for (r0, z0, o0), (r1, z1, o1) in zip(((.45, .76, 0), (.47, .72, .01), (.52, .35, .03)), ((.47, .72, .01), (.52, .35, .03), (.58, .015, .05))):
        for k in range(N):
            q = lambda i, r_, o: (r_ + o * math.cos(12 * TAU * i / N)) * 1.
            P = [(q(i, r_, o) * math.cos(TAU * i / N), q(i, r_, o) * math.sin(TAU * i / N), z) for i, r_, z, o in ((k, r1, z1, o1), (k + 1, r1, z1, o1), (k + 1, r0, z0, o0), (k, r0, z0, o0))]
            b.face(P, "clothc", "#3d1c52", smooth=True)
    b.face([(.45 * math.cos(TAU * k / N), .45 * math.sin(TAU * k / N), .76) for k in range(N)], "clothc", "#4a2362")
    for a, e in ((.3, .285), (.27, .262)):
        for k in range(N):
            f = lambda i, r_: (r_ * math.cos(TAU * i / N), r_ * math.sin(TAU * i / N), .7612)
            b.face([f(k, e), f(k, a), f(k + 1, a), f(k + 1, e)], "gold")
    rond(b, 0, 0, .76, ((.075, 0), (.07, .02), (.035, .045), (.055, .06)), LAITON, (1, 1, 1), 20)
    rond(b, 0, 0, .8, tuple((.085 * math.sin(math.pi * q / 10), .085 - .085 * math.cos(math.pi * q / 10)) for q in range(11)), "glossc", "#b8c4e6", 28)
    for k in range(5):
        a = -.5 + .25 * k
        F = Frame((.27 * math.sin(a), -.27 * math.cos(a), .7625), (math.cos(a), math.sin(a)))
        b.box(F, -.035, .035, -.06, .06, 0, .002, "clothc", "#efe6cf")
        b.box(F, -.027, .027, -.05, .05, .002, .0026, "clothc", ("#7a1f2b", "#1d4f86", "#c99a2e", "#1f5a3c", "#3d1c52")[k])
    for x, y, h in ((-.24, .2, .16), (.25, .19, .1), (.17, .28, .2)):
        bougie(b, x, y, .762, h)
    return b


def commode(v):
    """Commode ancienne : façade galbée, tiroirs, poignées de laiton, dessus de marbre."""
    b, c = MeshBuf(), ("#4a2412", "#6b3f1f", "#2f1a10")[v % 3]
    n = 12
    for z0, z1, k0, k1 in ((.16, .3, .0, .05), (.3, .55, .05, .08), (.55, .84, .08, .02)):
        for i in range(n):
            a, e = -.55 + 1.1 * i / n, -.55 + 1.1 * (i + 1) / n
            f = lambda x, k: -(k + .045 * math.cos(math.pi * x / 1.1))
            b.face([(a, f(a, k0), z0), (e, f(e, k0), z0), (e, f(e, k1), z1), (a, f(a, k1), z1)], "glossc", c, smooth=True)
    b.box(ID, -.55, .55, .0, .48, .16, .84, "glossc", shade(c, .9))
    for k, z in enumerate((.2, .42, .63)):
        h = .19
        y = -.1 - .02 * (k == 1)
        for x in (-.28, .28):
            b.tube([(x - .06, y - .03, z + h * .55), (x - .04, y - .05, z + h * .4), (x + .04, y - .05, z + h * .4), (x + .06, y - .03, z + h * .55)], .006, LAITON, n=6, smooth=True)
            rond(b, x, y - .035, z + h * .55, ((.0, 0), (.02, .004), (.02, .02), (0, .024)), LAITON, (1, 1, 1), 12)
        b.box(ID, -.53, .53, -.075, -.0, z - .014, z - .008, "clothc", "#120a06")
    b.box(ID, -.58, .58, -.09, .5, .84, .87, "glossc", ("#e6ddd2", "#8f3a30", "#d8d8d2")[v % 3])
    for x in (-.52, .52):
        for y in (.0, .44):
            b.tube([(x, y, .18), (x * 1.04, y - .02, .1), (x, y, 0)], .022, "glossc", c, n=8, r1=.012, smooth=True)
    return b


def horloge():
    """Horloge de parquet, 2,15 m."""
    b, c = MeshBuf(), "#4a2412"
    b.box(ID, -.26, .26, 0, .3, 0, .5, "glossc", c)
    cadre(b, ID, -.2, .2, .08, .44, "glossc", shade(c, 1.3), .03)
    b.box(ID, -.2, .2, .04, .28, .5, 1.5, "glossc", c)
    b.box(ID, -.13, .13, .03, .045, .6, 1.42, VERRE)
    cadre(b, Frame((0, .04, 0)), -.16, .16, .57, 1.45, "glossc", shade(c, 1.3), .03)
    b.tube([(0, .1, 1.4), (0, .1, .85)], .006, LAITON, n=6)
    F = Frame((0, .1, .8))
    b.face([(.07 * math.cos(TAU * k / 24), .095, .8 + .07 * math.sin(TAU * k / 24)) for k in range(24)], "gold")
    b.box(ID, -.26, .26, 0, .3, 1.5, 2.0, "glossc", c)
    b.face([(.19 * math.cos(TAU * k / 36), -.004, 1.75 + .19 * math.sin(TAU * k / 36)) for k in range(36)], "clothc", "#f1ead6")
    for k in range(36):
        f = lambda i, r_: (r_ * math.cos(TAU * i / 36), -.012, 1.75 + r_ * math.sin(TAU * i / 36))
        b.face([f(k, .19), f(k, .215), f(k + 1, .215), f(k + 1, .19)][::-1], "gold")
    for k in range(12):
        a = TAU * k / 12
        G = Frame((.155 * math.sin(a), -.006, 1.75 + .155 * math.cos(a)))
        b.box(G, -.005, .005, -.002, 0, -.014, .014, "clothc", "#15130f")
    b.box(ID, -.006, .006, -.012, -.008, 1.75, 1.89, "clothc", "#15130f")
    b.box(ID, -.09, 0, -.012, -.008, 1.745, 1.757, "clothc", "#15130f")
    moulure(b, Frame((-.28, 0, 0)), .56, 2.0, ((0, 0), (.03, .03), (.04, .08), (-.3, .08)), "glossc", c)
    for x in (-.2, 0, .2):
        rond(b, x, .12, 2.08, ((.02, 0), (.035, .03), (.02, .06), (.005, .09), (0, .1)), LAITON, (1, 1, 1), 12)
    return b


def lustre(v=0):
    """Lustre à bras de laiton et pampilles. Origine : au plafond."""
    b, rng = MeshBuf(), random.Random(680 + v)
    n, R0 = (8, .42) if v == 0 else (6, .33)
    rond(b, 0, 0, -.05, ((.09, .05), (.08, .02), (.02, 0)), LAITON, (1, 1, 1), 20)
    b.tube([(0, 0, 0), (0, 0, -.55)], .008, LAITON, n=6)
    rond(b, 0, 0, -1.12, ((0, 0), (.035, .02), (.07, .08), (.03, .16), (.05, .26), (.022, .34), (.04, .46), (.015, .57)), LAITON, (1, 1, 1), 20)
    for k in range(n):
        a = TAU * k / n
        P = [(r_ * math.cos(a), r_ * math.sin(a), z) for r_, z in ((.04, -.92), (R0 * .35, -1.05), (R0 * .7, -1.06), (R0 * .95, -.97), (R0, -.88))]
        b.tube(P, .011, LAITON, n=8, smooth=True)
        x, y = R0 * math.cos(a), R0 * math.sin(a)
        rond(b, x, y, -.89, ((.012, 0), (.05, .012), (.055, .022), (.0, .02)), LAITON, (1, 1, 1), 16)
        rond(b, x, y, -.87, ((.013, 0), (.013, .09), (0, .091)), "clothc", "#efe6cf", 10)
        rond(b, x, y, -.78, ((0, 0), (.013, .014), (.009, .04), (0, .062)), "neon", (1., .72, .4), 10)
        for q in range(3):
            z = -.92 - .035 * q
            rond(b, x * .99, y * .99, z - .03, ((0, 0), (.009, .012), (0, .028)), "glossc", "#eef4fa", 6)
        a2 = a + TAU / n
        for q in range(1, 9):                                    # guirlande de cristal d'un bras à l'autre
            t = q / 9
            px, py = x + (R0 * math.cos(a2) - x) * t, y + (R0 * math.sin(a2) - y) * t
            rond(b, px, py, -.89 - .1 * 4 * t * (1 - t), ((0, 0), (.0075, .008), (0, .016)), "glossc", "#eef4fa", 6)
    return b


def miroir_dore():
    """Grand miroir de cheminée à cadre doré. Origine : au mur, au milieu, z = 0 au milieu."""
    b = MeshBuf()
    b.box(ID, -.5, .5, -.02, 0, -.72, .72, "reflecteur")
    for t, e, d in ((.09, .035, .0), (.03, .055, .0), (.02, .045, .0)):
        cadre(b, ID, -.56 + .09 - t, .56 - .09 + t, -.78 + .09 - t, .78 - .09 + t, LAITON, (1, 1, 1), .02 + .3 * t, e)
    for k in range(-3, 4):
        rond(b, .075 * k, -.03, .78 + .05 * (3 - abs(k)) / 3, ((0, 0), (.035, .02), (.03, .06), (0, .09)), LAITON, (1, 1, 1), 12)
    return b


def vaisselier(v):
    """Vaisselier vitré : porcelaines et argenterie."""
    b, rng, c = MeshBuf(), random.Random(700 + v), ("#5b3a22", "#e2d9c4")[v % 2]
    b.box(ID, -.6, .6, 0, .45, .08, .85, "glossc" if v % 2 == 0 else "trimc", c)
    for s in (-.3, .3):
        cadre(b, Frame((s, 0, 0)), -.27, .27, .14, .8, "trimc", shade(c, 1.15), .05)
    b.box(ID, -.63, .63, -.03, .46, .85, .89, "trimc", shade(c, 1.1))
    b.box(ID, -.58, .58, .42, .44, .89, 2.15, "trimc", shade(c, .7))
    for s in (-.58, .55):
        b.box(ID, s, s + .03, .14, .44, .89, 2.15, "trimc", c)
    for k in range(3):
        z = .92 + .4 * k
        b.box(ID, -.55, .55, .15, .43, z - .02, z, "trimc", c)
        for i in range(5):
            x, t = -.44 + .22 * i, (i + k + v) % 3
            col = rng.choice(("#f1ede2", "#e6eef2", "#2f5fa0", "#c98a5a"))
            if t == 0:                                          # assiette debout
                M = [(x + .1 * math.cos(TAU * q / 24), .37 - .02 * math.sin(TAU * q / 24), z + .105 + .1 * math.sin(TAU * q / 24)) for q in range(24)]
                b.face(M, "glossc", "#f1ede2")
                b.face([(x + (px - x) * .6, py - .003, z + .105 + (pz - z - .105) * .6) for px, py, pz in M], "glossc", col)
            elif t == 1:
                rond(b, x, .28, z, ((.03, 0), (.06, .05), (.065, .1), (.03, .15), (.035, .18), (0, .18)), "glossc", col, 18)
            else:
                for q in range(3):
                    rond(b, x, .28, z + .045 * q, ((.03, 0), (.045, .05), (.04, .05), (0, .01)), "glossc", "#f1ede2", 16)
    cadre(b, Frame((0, .14, 0)), -.58, .58, .89, 2.15, "trimc", c, .05, .02)
    moulure(b, Frame((-.6, .12, 0)), 1.2, 2.13, ((0, 0), (.03, .03), (.06, .1), (-.32, .1)), "trimc", c)
    return b


def banquette(col="#6d1f2b"):
    """Banquette capitonnée de 1,5 m, dossier au mur (d = 0,62)."""
    b = MeshBuf()
    b.box(ID, -.75, .75, .06, .6, 0, .12, "trimc", "#1a100a")
    coussin(b, ID, -.75, .75, 0, .5, .12, .46, "clothc", col, .05)
    for i in range(6):
        coussin(b, Frame((-.625 + .25 * i, .62, .46), (1, 0)), -.124, .124, -.16, 0, 0, .62, "clothc", shade(col, 1.05), .045)
        rond(b, -.625 + .25 * i, .465, .8, ((0, -.012), (.012, 0), (0, .012)), LAITON, (1, 1, 1), 8)
    b.box(ID, -.76, .76, .44, .64, 1.08, 1.13, "trimc", "#3a2113")
    return b


def plante(v):
    """Grande plante en pot : palmier d'intérieur ou figuier."""
    b, rng = MeshBuf(), random.Random(720 + v)
    rond(b, 0, 0, 0, ((.13, 0), (.17, .02), (.2, .3), (.215, .32), (.2, .34), (.17, .3), (0, .29)), "glossc", ("#e6e0d2", "#2f5a5a", "#a5563a")[v % 3], 28)
    for k in range(15 if v % 2 == 0 else 26):
        a, l = rng.uniform(0, TAU), rng.uniform(.6, 1.0)
        if v % 2 == 0:                                          # palme arquée et ses folioles
            h, por = rng.uniform(1.0, 1.7), rng.uniform(.35, .7)
            pt = lambda t: (math.cos(a) * por * t, math.sin(a) * por * t, .3 + h * t - .55 * h * t ** 3)
            b.tube([pt(t / 6) for t in range(7)], .008, "leaf", (.5, .7, .4), n=4, r1=.003)
            for q in range(4, 19):
                t = q / 19
                x, y, z = pt(t)
                for s in (-1, 1):
                    L = .3 * math.sin(math.pi * min(1, t * 1.02)) + .05
                    ex, ey = x - math.sin(a) * s * L * .8 + math.cos(a) * L * .5, y + math.cos(a) * s * L * .8 + math.sin(a) * L * .5
                    b.face([(x, y, z), ((x + ex) / 2 + math.cos(a) * .014, (y + ey) / 2 + math.sin(a) * .014, z + .01), (ex, ey, z - L * .45), ((x + ex) / 2 - math.cos(a) * .014, (y + ey) / 2 - math.sin(a) * .014, z + .01)], "leaf")
        else:
            z, r_ = rng.uniform(.75, 1.75), rng.uniform(.05, .3)
            x, y = r_ * math.cos(a), r_ * math.sin(a)
            u, w = rng.uniform(.13, .2), rng.uniform(.06, .09)
            for q in range(4):
                g = a + q * 1.9
                cx, cy = math.cos(g), math.sin(g)
                b.face([(x, y, z), (x + cx * u - cy * w, y + cy * u + cx * w, z + .05), (x + cx * 2 * u, y + cy * 2 * u, z - .03), (x + cx * u + cy * w, y + cy * u - cx * w, z + .05)], "leaf")
    if v % 2:
        b.tube([(0, 0, .3), (.03, .02, .9), (0, .0, 1.6)], .022, "trimc", "#6b5a44", n=8, r1=.012, smooth=True)
    return b


def bureau():
    """Secrétaire : plateau de cuir, lampe verte, papiers."""
    b, c = MeshBuf(), "#4a2412"
    b.box(ID, -.65, .65, -.35, .35, .72, .76, "glossc", c)
    b.box(ID, -.55, .55, -.27, .22, .76, .763, "clothc", "#1f3b30")
    for s in (-.62, .24):
        b.box(ID, s, s + .38, -.32, .32, .08, .72, "glossc", shade(c, .9))
        for k in range(3):
            cadre(b, Frame((s + .19, -.32, 0)), -.17, .17, .1 + .205 * k, .29 + .205 * k, "glossc", shade(c, 1.3), .02, .01)
            rond(b, s + .19, -.35, .19 + .205 * k, ((0, 0), (.012, .005), (.012, .015), (0, .02)), LAITON, (1, 1, 1), 10)
    rond(b, .42, .15, .76, ((.075, 0), (.07, .015), (.012, .025), (.012, .3)), LAITON, (1, 1, 1), 16)
    rond(b, .42, .15, 1.02, ((.11, 0), (.09, .06), (.03, .085), (0, .09)), "glossc", "#1f6a48", 20)
    rond(b, .42, .15, 1.02, ((0, .01), (.09, .008)), "lampglass", (1, 1, 1), 16)
    for k in range(3):
        b.box(Frame((-.1 + .06 * k, -.05, .763 + .0015 * k), (math.cos(.2 * k - .1), math.sin(.2 * k - .1))), -.105, .105, -.148, .148, 0, .0014, "clothc", "#efe9d8")
    return b


def buffet():
    b = commode(1)
    rond(b, -.35, .2, .87, ((.05, 0), (.075, .1), (.04, .2), (.05, .24)), "glossc", "#2f5fa0", 20)
    commerce.bouquet(b, random.Random(12), -.35, .2, 1.08, .1, .28, 14)
    bouteilles(b, .1, .45, .22, .87, random.Random(5), .11)
    return b


NOUVEAUX = {"com_echelle": echelle, "com_table_voyance": table_voyance, "com_horloge": horloge, "com_miroir_dore": miroir_dore, "com_bureau": bureau, "app_buffet": buffet,
            **{f"com_mur_livres{v}": (lambda v=v: mur_livres(v)) for v in range(4)}, **{f"com_table_livres{v}": (lambda v=v: table_livres(v)) for v in range(2)},
            **{f"com_mur_masques{v}": (lambda v=v: mur_masques(v)) for v in range(3)}, **{f"com_rayon_curiosites{v}": (lambda v=v: rayon_curiosites(v)) for v in range(3)},
            **{f"com_commode{v}": (lambda v=v: commode(v)) for v in range(3)}, **{f"com_lustre{v}": (lambda v=v: lustre(v)) for v in range(2)},
            **{f"com_vaisselier{v}": (lambda v=v: vaisselier(v)) for v in range(2)}, **{f"com_banquette{v}": (lambda v=v: banquette(("#6d1f2b", "#1f3b30")[v])) for v in range(2)},
            **{f"app_plante{v}": (lambda v=v: plante(v)) for v in range(3)}}
MEUBLES.update(NOUVEAUX)
SOLIDES += ("mur_livres", "table_livres", "table_voyance", "rayon_curiosites", "commode", "horloge", "vaisselier", "banquette", "bureau", "buffet", "app_plante", "canape", "fauteuil", "app_lit", "armoire", "cuisine", "cheminee", "bibliotheque", "app_table", "baignoire", "lavabo", "app_wc", "table_basse")


class _Soi:
    """Ce module vu de commerces_meubles (Blender l'exécute comme __main__, on ne peut pas l'importer)."""

    def __getattr__(self, n):
        try:
            return globals()[n]
        except KeyError:
            raise AttributeError(n)

    def __setattr__(self, n, v):
        globals()[n] = v


SOIGNES = CM.installe(_Soi())                                # faux sans assets/interieurs : les meubles ci-dessus restent


# ------------------------------------------------------------------ salle
DECOR = {1: dict(mur="#5a2f28", bas="#2d1a10", plafond="#8a7258", moul="#2d1a10", sol="planks"), 7: dict(mur="#cfe0d6", bas="#f0ebdd", plafond="#f2eee2", moul="#f0ebdd", sol="damier"),
         3: dict(mur="#8fa19b", bas="#e8dfc8", plafond="#efe9da", moul="#e8dfc8", sol="planks"), 2: dict(mur="#ece8df", bas="#ece8df", plafond="#f4f1ea", moul="#f4f1ea", sol="planks"),
         8: dict(mur="#b0793a", bas="#4a2c18", plafond="#d8ccb4", moul="#4a2c18", sol="planks"), 5: dict(mur="#dfe3cf", bas="#7d8f7c", plafond="#f2eee2", moul="#f0ebdd", sol="tomettes"),
         APPART: dict(mur="#d9cdb0", bas="#efe9dc", plafond="#f2eee2", moul="#efe9dc", sol="planks")}
DECOR.update({0: dict(mur="#3a2440", bas="#1d1220", plafond="#4a3a4e", moul="#1d1220", sol="planks"), 6: dict(mur="#5a6a58", bas="#3a2618", plafond="#e6dcc4", moul="#3a2618", sol="planks"),
              9: dict(mur="#a8584a", bas="#e8dfc8", plafond="#f0e9d8", moul="#e8dfc8", sol="planks")})
PALETTES = {0: ({}, dict(mur="#1f3b38", plafond="#38504c"), dict(mur="#5a1f2b", plafond="#5a3a3a")),
            1: ({}, dict(mur="#23403a", plafond="#7a725a"), dict(mur="#27344a", plafond="#7a7060"), dict(mur="#8a5a2c", plafond="#9a8a6a")),
            2: ({}, dict(mur="#dfe3e4", bas="#dfe3e4"), dict(mur="#e6dccb", bas="#e6dccb")),
            3: ({}, dict(mur="#6a7f94"), dict(mur="#b48a72"), dict(mur="#5f7466")),
            5: ({}, dict(mur="#ecdcd2", bas="#b0897c"), dict(mur="#d5e0e2", bas="#5f7f88")),
            6: ({}, dict(mur="#6d3a30"), dict(mur="#3f5468"), dict(mur="#8a7a4a")),
            7: ({}, dict(mur="#f0d8cf", bas="#fbf3ea"), dict(mur="#f0e2b8", bas="#5f8f88", moul="#fbf3e2"), dict(mur="#bcd2dc", bas="#f4f0e6")),
            8: ({}, dict(mur="#3f6a78", bas="#22333a", moul="#22333a"), dict(mur="#8a3a34")),
            9: ({}, dict(mur="#4f6a5a"), dict(mur="#c2a66a"), dict(mur="#5a6a86"))}
MURS_APPART = ("#e3d9c2", "#a9bab0", "#dcc0a2", "#c3c9b4", "#b9c6d0", "#e0c9c2", "#8fa396", "#efe6d2", "#c9b07a")


class Salle:
    def __init__(self, B, genre, F, L, prof, haut, baies):
        self.B, self.genre, self.F, self.L, self.baies = B, genre, F, L, baies
        self.rng = random.Random(B["seed"] + 77)
        self.x0, self.x1, self.y0 = .12, L - .12, MUR
        self.y1 = min(prof - .45, 11.5)
        self.H = min(haut - .3, 3.75)
        self.b, self.obj, self.lampes = MeshBuf(), [], []
        self.D = dict(DECOR[genre])
        self.xp, self.xp_reel, self.buts, self.vendeur = 0., genre != APPART, [], None
        self.v = self.rng.randrange(1 << 16)                     # variante de la salle
        if genre == APPART:
            self.D["mur"] = self.rng.choice(MURS_APPART)
        else:
            self.D.update(PALETTES[genre][self.v % len(PALETTES[genre])])
        papier = genre in (0, 3, APPART, 6, 9) and self.v % 3 != 0     # papier peint : damas ou rayures à bouquets
        brique = genre in (1, 8) and self.v % 2 == 1
        self.matmur = f"i_papier{0 if genre == 0 else self.v // 3 % 2}" if papier else "i_brique" if brique else "i_mur"
        if brique and int(self.D["mur"][1:3], 16) > 1.3 * int(self.D["mur"][5:7], 16):       # murs chauds : la brique garde sa couleur ; murs froids : brique peinte
            self.D["mur"] = "#cfc4ba"
        self.cloisons, self.notes = [], []
        self.gens, self.sieges, self.inter, self.vu = [], [], [], None

    def mur(self, F, s0, s1, z0, z1):
        """Pan de mur : enduit peint, brique ou papier peint, motif continu d'un pan à l'autre."""
        if s1 - s0 > .002:
            self.b.wall(F, s0, s1, z0, z1, self.matmur, self.D["mur"])

    def pose(self, nom, x, y, z=0., rot=0., ech=1.):
        if nom.startswith("vie_") and nom not in MEUBLES:       # objet tiré d'un modèle absent (sans assets/interieurs)
            return
        self.obj.append([nom, round(x, 3), round(y, 3), round(z, 3), round(math.degrees(rot), 1), ech])

    def lampe(self, x, y, z, force=1., k=3000, rayon=7.):
        self.lampes.append([round(x, 2), round(y, 2), round(z, 2), force, k, rayon])

    # -------- coque : sol, murs, plafond, moulures
    def coque(self):
        b, D, H = self.b, self.D, self.H
        x0, x1, y0, y1 = self.x0, self.x1, self.y0, self.y1
        if D["sol"] == "planks":
            b.flat(ID, x0, x1, R, y1, .02, "i_parquet" if self.genre in (2, 3, 6, 9, APPART) and self.v % 4 else "i_plancher")
        else:
            pas = .4 if D["sol"] == "damier" else .22
            nx, ny = int((x1 - x0) / pas) + 1, int((y1 - R) / pas) + 1
            for i in range(nx):
                for j in range(ny):
                    a, c = x0 + i * pas, R + j * pas
                    if D["sol"] == "damier":
                        col = shade("#e9e5da" if (i + j) % 2 else "#23262a", self.rng.uniform(.88, 1.))
                    else:
                        col = shade("#94614c", self.rng.uniform(.7, 1.05))
                    b.flat(ID, a + .002, min(a + pas, x1) - .002, c + .002, min(c + pas, y1) - .002, .02, "i_marbre" if D["sol"] == "damier" else "i_terre", col)
            b.flat(ID, x0, x1, R, y1, .017, "i_mat", "#6e675c")
        murs = [Frame((x0, y1, 0), (1, 0)), Frame((x0, y0, 0), (0, 1)), Frame((x1, y1, 0), (0, -1))]     # fond, gauche, droite : la salle est du côté -d
        longs = [x1 - x0, y1 - y0, y1 - y0]
        zb = .0 if self.genre in (2, APPART) else 1.0
        for F, L in zip(murs, longs):
            self.mur(F, 0, L, zb, H)
            if zb:
                b.wall(F, 0, L, 0, zb, "trimc", D["bas"])
                n = max(1, round(L / .75))
                for k in range(n):
                    cadre(b, F, L * k / n + .06, L * (k + 1) / n - .06, .22, zb - .1, "trimc", shade(D["bas"], 1.12), .035, .014)
                moulure(b, F, L, zb - .03, ((0, 0), (.03, .015), (.035, .04), (0, .055)), "trimc", D["bas"])
            moulure(b, F, L, .02, ((.022, 0), (.022, .13), (.01, .15), (0, .15)), "trimc", D["bas"] if zb else "#dcd7cb")
            moulure(b, F, L, H - .2, ((0, 0), (.02, .02), (.03, .07), (.09, .13), (.13, .15), (.13, .2)), "trimc", D["moul"])
        # mur de façade, vu de dedans
        G, L = Frame((self.L, y0, 0), (-1, 0)), self.L
        ops = [(L - o["s"], o["w"], o["h"], o["arche"], o["bas"]) for o in self.baies]
        xa = L - x1
        for c, w, h, arche, bas in sorted(ops):
            a, e = c - w / 2, c + w / 2
            self.mur(G, xa, a, 0, H)
            if bas > .1:
                self.mur(G, a, e, 0, bas)
                b.face([G.p(a, 0, bas), G.p(e, 0, bas), G.p(e, y0 - R, bas), G.p(a, y0 - R, bas)], "trimc", D["moul"])
            if arche:
                r, zs = w / 2, h - w / 2
                arc = [(c - r * math.cos(math.pi * k / 18), zs + r * math.sin(math.pi * k / 18)) for k in range(19)]
                for (p, u), (q, v) in zip(arc, arc[1:]):
                    b.face([G.p(p, 0, u), G.p(q, 0, v), G.p(q, 0, H), G.p(p, 0, H)], self.matmur, D["mur"], [(p, u), (q, v), (q, H), (p, H)])
                    b.face([G.p(q, 0, v), G.p(p, 0, u), G.p(p, y0 - R, u), G.p(q, y0 - R, v)], "trimc", D["moul"])
            else:
                zs = h
                self.mur(G, a, e, h, H)
                b.face([G.p(e, 0, h), G.p(a, 0, h), G.p(a, y0 - R, h), G.p(e, y0 - R, h)], "trimc", D["moul"])
            b.face([G.p(a, 0, 0), G.p(a, y0 - R, 0), G.p(a, y0 - R, zs), G.p(a, 0, zs)], "trimc", D["moul"])
            b.face([G.p(e, y0 - R, 0), G.p(e, 0, 0), G.p(e, 0, zs), G.p(e, y0 - R, zs)], "trimc", D["moul"])
            xa = e
        self.mur(G, xa, L - self.x0, 0, H)
        moulure(b, G.at(L - x1), x1 - x0, H - .2, ((0, 0), (.02, .02), (.03, .07), (.09, .13), (.13, .15), (.13, .2)), "trimc", D["moul"])
        # plafond : lames et poutres
        b.face([(x0, y1, H), (x1, y1, H), (x1, y0, H), (x0, y0, H)], "trimc", D["plafond"])
        if self.genre in (1, 8):
            n = int((y1 - y0) / .95)
            for k in range(n):
                y = y0 + (y1 - y0) * (k + .5) / n
                b.box(ID, x0, x1, y - .06, y + .06, H - .16, H, "beam")
        else:
            n = int((x1 - x0) / .14)
            for k in range(1, n):
                x = x0 + (x1 - x0) * k / n
                b.box(ID, x - .004, x + .004, y0, y1, H - .006, H, "trimc", shade(D["plafond"], .6))
        if self.genre == APPART:
            return
        # porte de service au fond (fermée)
        xp = self.xp = (x1 - .75) if self.porte < self.L / 2 else (x0 + .75)
        F = Frame((xp, y1, 0))
        b.box(F, -.41, .41, -.035, 0, .02, 2.1, "trimc", shade(D["bas"], .8))
        cadre(b, F, -.5, .5, .02, 2.2, "trimc", D["moul"], .09, .05)
        for z0, z1 in ((.2, .95), (1.08, 1.95)):
            cadre(b, F, -.32, .32, z0, z1, "trimc", shade(D["bas"], .95), .035, .012, -.035)
        rond(b, xp + .33, y1 - .09, 1.0, ((0, 0), (.025, .008), (.03, .025), (.025, .042), (0, .05)), LAITON, (1, 1, 1), 12)

    @property
    def porte(self):
        return next(o["s"] for o in self.baies if o.get("ouvrable"))

    def libre(self, x, r=.9):
        return abs(x - self.porte) > r

    # -------- appartement : séjour et cuisine sur la rue, chambre et salle de bains derrière
    def cloison(self, F, L, portes):
        """Cloison de 12 cm (face avant en d = 0), percée de portes de 0,9 x 2,15 m avec chambranles."""
        b, D, H, e = self.b, self.D, self.H, .12
        for G, sens in ((F, 1), (Frame(F.p(L, e, 0), (-F.u[0], -F.u[1])), -1)):
            x = 0.
            for c in sorted(portes if sens > 0 else [L - c for c in portes]):
                self.mur(G, x, c - .45, 0, H)
                self.mur(G, c - .45, c + .45, 2.15, H)
                cadre(b, G, c - .55, c + .55, -.1, 2.25, "trimc", D["moul"], .1, .02)
                moulure(b, G.at(x), c - .55 - x, .02, ((.02, 0), (.02, .13), (.0, .15)), "trimc", D["moul"])
                x = c + .45
            self.mur(G, x, L, 0, H)
            moulure(b, G.at(x + .1), L - x - .1, .02, ((.02, 0), (.02, .13), (.0, .15)), "trimc", D["moul"])
            moulure(b, G, L, H - .16, ((0, 0), (.02, .02), (.08, .1), (.1, .16)), "trimc", D["moul"])
        for c in portes:
            for s in (c - .45, c + .45):
                b.box(F, s - .005, s + .005, 0, e, 0, 2.15, "trimc", D["moul"])
            b.box(F, c - .45, c + .45, 0, e, 2.145, 2.155, "trimc", D["moul"])

    def appartement(self):
        x0, x1, y0, y1, H, rng = self.x0, self.x1, self.y0, self.y1, self.H, self.rng
        G, Dr = math.pi / 2, -math.pi / 2
        v = rng.randrange(2)
        for o in self.baies:
            if o.get("fenetre"):
                self.pose(f"app_rideaux{v}", o["s"], y0, 0, math.pi)
        ym = y0 + (y1 - y0) * .56                                                       # cloison entre séjour et chambre
        cote = 1 if self.porte > self.L / 2 else -1                                     # +1 : l'entrée est à droite
        W = x1 - x0
        xb = x1 - 2.3 if cote > 0 else x0 + 2.3                                         # cloison de la salle de bains (du côté de l'entrée)
        dch = max(.62, min((W - 2.3) * .72, W - 3.75))
        pch = x0 + dch if cote > 0 else x1 - dch                                        # porte de la chambre
        self.cloison(Frame((x0, ym, 0)), W, [pch - x0])
        # salle de bains : cloison le long de y, porte sur la chambre
        self.cloison(Frame((xb + .06, ym + .12, 0), (0, 1)), y1 - ym - .12, [.95])
        mur, rmur = (x0, G) if cote > 0 else (x1, Dr)                                   # grand mur du séjour, à l'opposé de l'entrée
        opp, ropp = (x1, Dr) if cote > 0 else (x0, G)
        s = 1 if cote > 0 else -1                                                       # vers la salle depuis le grand mur
        yc = y0 + (ym - y0) * .47
        self.pose("app_cheminee", mur + s * .3, yc, 0, rmur)
        self.pose(f"app_bibliotheque{v}", mur + s * .3, min(yc + 1.5, ym - .6), 0, rmur)
        self.pose(f"app_tapis{v}", mur + s * 1.95, yc, .02, math.pi / 2)
        self.pose("app_table_basse", mur + s * 1.75, yc + .5, .03, math.pi / 2)              # décalée : une place du canapé reste libre pour s'asseoir (F)
        self.pose(f"app_canape{self.v % 3}", mur + s * 2.35, yc, .02, -rmur + math.pi if False else (Dr if s > 0 else G))
        self.pose(f"app_fauteuil{self.v // 3 % 4}", mur + s * 1.35, yc - 1.75, .02, math.pi)
        self.pose("app_lampadaire", mur + s * .5, yc - 1.35, .02)
        self.lampe(mur + s * .5, yc - 1.35, 1.9, .5, 2700, 5.)
        # cuisine au fond du côté de l'entrée, contre la cloison ; table devant
        xk = opp - s * 1.62
        if abs(pch - xk) < 2.05:
            xk = opp - s * 1.55
        self.pose("app_cuisine", xk, ym - .62, .02)
        xt, yt = opp - s * 1.15, ym - 2.35
        self.pose(f"app_table{self.v // 2 % 2}", xt, yt, .02, math.pi / 2)
        for dx, a in ((-.68, G + math.pi), (.68, G)):
            for dy in (-.3, .3):
                self.pose(("app_chaise", "app_chaise1")[self.v // 5 % 2], xt + dx, yt + dy, .02, a)
        for k, y in enumerate((yt, y0 + 1.3)):
            self.pose(f"com_tableau{(1, 6)[k]}", opp, y, 1.75, ropp)
        self.pose("com_tableau2" if v else "com_tableau5", mur, y0 + 1.1, 1.75, rmur)
        for x, y in ((mur + s * 1.9, yc), (xt, yt)):
            self.pose("com_lampe_creme" if x == xt else "com_ventilateur", x, y, H)
            self.lampe(x, y, H - 1., .75, 2800)
        # chambre
        bx0, bx1 = (x0, xb) if cote > 0 else (xb, x1)
        xl = (bx0 + bx1) / 2 - s * .15
        self.pose(f"app_lit{v}", xl, y1 - 2.12, .02)
        for t in (-1.12, 1.12):
            if bx0 + .25 < xl + t < bx1 - .25:
                self.pose(("app_chevet", "app_chevet1")[self.v // 7 % 2], xl + t, y1 - .42, .02)
                self.lampe(xl + t, y1 - .3, 1.15, .3, 2600, 3.5)
        self.pose(("app_armoire", "app_armoire1")[self.v // 11 % 2], mur + s * .6, ym + 1.1, .02, rmur)
        self.pose(f"app_tapis{1 - v}", xl, y1 - 2.3, .02)
        self.pose("com_tableau0", xl, y1, 1.75)
        self.pose("app_plafonnier", xl, (ym + y1) / 2, H)
        self.lampe(xl, (ym + y1) / 2, H - .35, .6, 2800)
        # salle de bains : damier, baignoire, lavabo, toilettes
        a0, a1 = (xb + .07, x1) if cote > 0 else (x0, xb - .07)
        for i in range(int((a1 - a0) / .2) + 1):
            for j in range(int((y1 - ym - .12) / .2) + 1):
                a, c = a0 + .2 * i, ym + .12 + .2 * j
                self.b.flat(ID, a, min(a + .199, a1), c, min(c + .199, y1), .026, "i_email", "#efece4" if (i + j) % 2 else "#3d5560")
        self.pose("app_baignoire", opp - s * .55, y1 - 1.95, .026)
        self.pose("app_lavabo", opp - s * .5, ym + 1.55, .026, ropp)
        self.pose("app_wc", (a0 + a1) / 2 - s * .55, y1 - .72, .026)
        self.pose("app_plafonnier", (a0 + a1) / 2, (ym + y1) / 2, H)
        self.cloisons = [(x0, ym, x1, ym + .12, pch, None), (xb - .06, ym, xb + .06, y1, None, ym + .12 + .95)]
        self.buts = [(xl, ym + .7), ((a0 + a1) / 2, ym + 1.0)]
        # ce qui suit n'est gardé que s'il reste de la place (voir epure)
        self.pose("com_miroir_dore", mur, yc, 2.05, rmur)
        self.pose(f"app_plante{self.v % 3}", mur + s * .42, y0 + .45, .02)
        self.pose(f"com_commode{self.v % 3}", opp - s * .5, y0 + 2.2, .02, ropp)
        self.pose("app_buffet", opp - s * .5, yt - 1.5, .02, ropp)
        self.pose("com_bureau", (bx0 + bx1) / 2 + s * 1.2, ym + .6, .02, math.pi)
        self.pose(f"com_commode{(self.v + 1) % 3}", mur + s * .5, y1 - 1.6, .02, rmur)
        self.pose(f"app_plante{(self.v + 1) % 3}", opp - s * .42, ym - .5, .02)
        if W > 7.2:                                                                     # grande pièce : coin lecture au milieu
            xm = mur + s * (W * .56)
            self.pose(f"app_tapis{1 - v}", xm, y0 + 1.7, .02)
            for t in (-.75, .75):
                self.pose(f"app_fauteuil{(self.v + 1) % 4}", xm + t, y0 + 2.0, .02, .25 * (1 if t > 0 else -1))
            self.pose("com_horloge", xm, ym - .32, .02)
            self.pose(f"com_vaisselier{v}", xm + s * 1.1, ym - .5, .02)
            self.pose("com_lustre1", xm, y0 + 1.7, H)
            self.lampe(xm, y0 + 1.7, H - 1.05, .6, 2700)
        self.lampe((a0 + a1) / 2, (ym + y1) / 2, H - .35, .5, 3200, 5.)
        rv = random.Random(self.v)
        self.pose(f"vie_manteau{rv.randrange(3)}", opp, y0 + rv.uniform(.75, 1.2), 0, ropp)
        if rv.random() < .5:
            self.pose("vie_valise", mur + s * .25, ym + rv.uniform(2.1, 2.6), .02, rmur)
        if rv.random() < .35:
            self.pose(f"vie_cartons{rv.randrange(3)}", opp - s * .05, ym - 1.2, .02, ropp)
        self.vendeur = None

    # -------- meubles
    def meubles(self):
        if self.genre == APPART:
            return self.appartement()
        g, x0, x1, y0, y1, H, rng = self.genre, self.x0, self.x1, self.y0, self.y1, self.H, self.rng
        G, Dr = math.pi / 2, -math.pi / 2                    # contre le mur de gauche, de droite
        for o in self.baies:
            if o["vitrine"]:
                self.pose(f"com_podium{g}", o["s"], y0 + .02)
        gauche = self.porte > self.L / 2                     # le côté le plus large est à gauche de la porte
        loin = lambda n, a, e: [a + (e - a) * (k + .5) / n for k in range(n)]
        xm = (x0 + x1) / 2
        if g == 1:                                           # bar de jazz
            s, rot, xb = (1, G, x0) if gauche else (-1, Dr, x1)
            n = int((y1 - 4.4) / 1.2)
            for k in range(n):
                self.pose(f"com_arriere_bar{k % 3}", xb + s * .42, 1.9 + 1.2 * k, 0, rot)
            m = int(1.2 * n)
            for k in range(m):
                self.pose("com_comptoir", xb + s * 1.95, 1.8 + k, 0, rot)
                if k % 1 == 0 and k:
                    self.pose("com_tabouret", xb + s * 2.35, 1.35 + k)
                if k % 2 == 1:
                    self.pose("com_lampe", xb + s * 1.7, 1.8 + k, H - .16)
                    self.lampe(xb + s * 1.7, 1.8 + k, H - 1.32, .8, 2700)
            self.pose("com_caisse", xb + s * 1.95, 1.8, 1.08, rot)
            xt = x1 - .75 if gauche else x0 + .75
            for k, y in enumerate(loin(3, 2.6, y1 - 2.6)):
                self.pose("com_gueridon", xt, y)
                self.pose("com_chaise", xt, y - .62, .02, math.pi)
                self.pose("com_chaise", xt, y + .62, .02, 0)
                self.pose(f"com_tableau{(1, 4, 6)[k]}", x1 if gauche else x0, y, 1.95, Dr if gauche else G)
            self.pose("com_lampe", xt - s * -.0, (2.6 + y1 - 2.6) / 2, H - .16)
            self.lampe(xt, (2.6 + y1 - 2.6) / 2, H - 1.32, .8, 2700)
            self.b.box(ID, xm - .3, x1 if gauche else x0 + (xm - x0) * 2, y1 - 1.7, y1, .02, .2, "planks")
            xs = (xm - .3 + x1) / 2
            self.xp_masque = True
            self.pose("com_piano", xs, y1 - .75, .2)
            self.pose("com_neon_jazz", xs, y1, 2.3)
            self.lampe(xs, y1 - 1.1, H - .5, .7, 2600)
        elif g == 7:                                         # pâtisserie, café
            xc = xm
            for k in range(3):
                self.pose(f"com_vitrine_gateaux{k % 2}", xc - 1.2 + 1.2 * k, y1 - 2.2)
            for k in range(2):
                self.pose("com_comptoir_clair", xc + 2.3 + k, y1 - 2.16)
            self.pose("com_caisse", xc + 2.3, y1 - 2.16, 1.08)
            for s in (-1, 1):
                self.pose("com_ardoise", xc + 1.05 * s, y1, 2.35)
            T = [(x, y) for x in loin(max(2, int(self.L / 2.4)), x0 + .3, x1 - .3) for y in loin(max(1, int((y1 - 5) / 2.)), y0 + 1.6, y1 - 3.2) if self.libre(x, 1.25)]
            for x, y in T:
                a = rng.uniform(-.4, .4)
                self.pose("com_gueridon", x, y, .02)
                for t in (a, a + math.pi):
                    self.pose("com_chaise", x + .62 * math.sin(t), y - .62 * math.cos(t), .02, t + math.pi)
            for x in loin(3, x0, x1):
                self.pose("com_lampe_creme", x, y1 - 2.0, H)
                self.lampe(x, y1 - 2.0, H - .98, .8, 3000)
                self.pose("com_ventilateur" if abs(x - xm) < .5 else "com_lampe_creme", x, y0 + 2.6, H)
                self.lampe(x, y0 + 2.6, H - .98, .8, 3000)
            for k, y in enumerate(loin(3, y0 + 1., y1 - 1.5)):
                self.pose(f"com_tableau{(0, 5, 3)[k]}", x0, y, 1.9, G)
                self.pose(f"com_tableau{(6, 0, 4)[k]}", x1, y, 1.9, Dr)
        elif g == 3:                                         # chapelier
            n = int((y1 - y0 - 1.4) / 1.24)
            for k in range(n):
                self.pose(f"com_rayon_chapeaux{k % 3}", x0 + .42, y0 + 1.2 + 1.24 * k, 0, G)
                self.pose(f"com_rayon_chapeaux{(k + 1) % 3}", x1 - .42, y0 + 1.2 + 1.24 * k, 0, Dr)
            for k in range(3):
                self.pose("com_comptoir_clair", xm - 1 + k, y1 - 1.9)
            self.pose("com_caisse_ancienne", xm + .8, y1 - 1.9, 1.08)
            for k in range(3):
                self.pose(f"com_rayon_chapeaux{k}", xm - 1.24 + 1.24 * k, y1 - .42)
            self.pose("com_miroir", x0 + 2.2, y1 - .4)
            for i, x in enumerate(loin(3, x0 + 1.2, x1 - 1.2)):
                for j, y in enumerate(loin(2, y0 + 1.4, y1 - 3)):
                    if self.libre(x, 1.1):
                        self.pose(f"com_table_chapeaux{(i + j) % 2}", x, y, .02, i + j)
                    self.pose("com_lampe_creme", x, y, H)
                    self.lampe(x, y, H - .98, .85, 3200)
            self.lampe(xm, y1 - 1.6, H - .5, .7, 3200)
        elif g == 2:                                         # galerie
            for k, y in enumerate(loin(4, y0 + .6, y1 - 1.)):
                self.pose(f"com_tableau{(2, 1, 5, 4)[k]}", x0, y, 1.62, G)
                self.pose(f"com_tableau{(4, 0, 7, 2)[k]}", x1, y, 1.62, Dr)
            for k, x in enumerate(loin(3, x0 + 1.5 if self.xp < xm else x0, x1 if self.xp < xm else x1 - 1.5)):
                self.pose(f"com_tableau{(5, 2, 0)[k]}", x, y1, 1.62)
            self.pose("com_banc", xm, (y0 + y1) / 2, .02, math.pi / 2)
            self.pose("com_socle0", xm, y0 + 2.2)
            self.pose("com_socle1", xm, y1 - 3.2)
            self.pose("com_comptoir_clair", self.xp + (1.7 if self.xp < xm else -1.7), y1 - 1.7)
            for x in loin(2, x0, x1):
                for y in loin(3, y0, y1):
                    self.lampe(x, y, H - .35, .6, 3700)
                    rond(self.b, x, y, H - .1, ((.05, 0), (.06, .1)), "glossc", "#e8e6e0", 14)
                    rond(self.b, x, y, H - .098, ((0, 0), (.045, .004)), "lampglass", (1, 1, 1), 14)
        elif g == 8:                                         # disquaire
            for i, x in enumerate(loin(int((self.L - 2.4) / 2.35), x0 + 1.1, x1 - 1.1)):
                for j, y in enumerate(loin(int((y1 - 4.4) / 2.), y0 + 1.6, y1 - 2.7)):
                    if self.libre(x, 1.25):
                        self.pose(f"com_bac_vinyles{(i + j) % 3}", x, y, .02)
            for k, y in enumerate(loin(int((y1 - y0 - 1.6) / 1.3), y0 + .8, y1 - .8)):
                self.pose(f"com_pochettes{k % 3}", x0, y, 0, G)
                self.pose(f"com_pochettes{(k + 1) % 3}", x1, y, 0, Dr)
            s = 1 if self.xp < xm else -1
            for k in range(3):
                self.pose("com_comptoir", xm + s * (.2 + k), y1 - 1.75)
            self.pose("com_caisse", xm + s * 1.2, y1 - 1.75, 1.08)
            self.pose("com_platine", xm - s * 1.3, y1 - .55)
            for k in range(3):
                self.pose(f"com_pochettes{k}", xm + s * (-1.1 + 1.3 * k), y1)
            self.pose("com_neon_vinyl", xm + s * .9, y1, 2.95)
            for x in loin(3, x0, x1):
                for y in loin(2, y0 + .4, y1):
                    self.pose("com_lampe", x, y, H - .16)
                    self.lampe(x, y, H - 1.32, .85, 2900)
        elif g == 5:                                         # fleuriste
            for k, y in enumerate(loin(int((y1 - y0 - 1.6) / 1.5), y0 + 1., y1 - .6)):
                self.pose(f"com_gradins_fleurs{k % 3}", x0 + 1.02, y, 0, G)
                self.pose(f"com_gradins_fleurs{(k + 1) % 3}", x1 - 1.02, y, 0, Dr)
            for k in range(3):
                self.pose("com_comptoir_clair", xm - 1 + k, y1 - 1.8)
            self.pose("com_caisse", xm + 1., y1 - 1.8, 1.08)
            for k, x in enumerate(loin(3, x0 + 2., x1 - 2.)):
                if self.libre(x, 1.4):
                    self.pose("com_etabli_fleurs" if k % 2 else "seaux_fleurs", x, (y0 + y1) / 2 - .4, .02)
                self.pose(f"suspension{k}", x, y1 - 3., H)
                self.pose(f"suspension{(k + 1) % 3}", x + .8, y0 + 1.7, H)
                self.pose("com_lampe_creme", x, (y0 + y1) / 2, H)
                self.lampe(x, (y0 + y1) / 2, H - .98, .9, 3300)
                self.lampe(x, y1 - 1.6, H - .6, .5, 3300)
        elif g == 6:                                         # librairie
            n = int((y1 - y0 - .9) / 1.22)
            for k in range(n):
                self.pose(f"com_mur_livres{(k + self.v) % 4}", x0 + .4, y0 + .9 + 1.22 * k, 0, G)
                self.pose(f"com_mur_livres{(k + self.v + 2) % 4}", x1 - .4, y0 + .9 + 1.22 * k, 0, Dr)
            sc = 1 if self.xp < xm else -1
            for k in range(2):
                self.pose("com_comptoir", xm + sc * (.3 + k), y1 - 1.75)
            self.pose("com_caisse_ancienne", xm + sc * 1.1, y1 - 1.75, 1.08)
            for k in range(int((x1 - x0 - 2.4) / 1.22)):
                self.pose(f"com_mur_livres{k % 4}", (x1 - 1.1 - 1.22 * k) if sc > 0 else (x0 + 1.1 + 1.22 * k), y1 - .4)
            self.pose("com_echelle", x0 + .42, y0 + 2.7, 0, G)
            nt = max(1, int((x1 - x0 - 2.4) / 2.6))
            for i, x in enumerate(loin(nt, x0 + 1., x1 - 1.)):
                for j, y in enumerate(loin(max(1, int((y1 - 4.6) / 1.9)), y0 + 1.3, y1 - 2.7)):
                    self.pose(f"com_table_livres{(i + j) % 2}", x, y, .02, math.pi / 2)
                self.pose("com_lampe", x, y0 + 2.2, H)
                self.lampe(x, y0 + 2.2, H - 1.16, .85, 2900)
                self.pose("com_lampe", x, y1 - 3.2, H)
                self.lampe(x, y1 - 3.2, H - 1.16, .85, 2900)
            self.pose(f"app_fauteuil{self.v % 4}", x0 + 1.5, y1 - 2.9, .02, G)
            self.pose("app_lampadaire", x0 + 1.05, y1 - 2.2, .02)
            self.lampe(xm + sc * .8, y1 - 1.3, H - .5, .6, 2900)
        elif g == 0:                                         # curiosités, masques et voyance
            for k in range(int((y1 - y0 - 1.) / 1.24)):
                a, c_ = ("com_mur_masques", "com_rayon_curiosites") if k % 2 else ("com_rayon_curiosites", "com_mur_masques")
                y = y0 + 1. + 1.24 * k
                self.pose(f"{a}{k % 3}", x0 + (.4 if "rayon" in a else 0), y, 0, G)
                self.pose(f"{c_}{(k + 1) % 3}", x1 - (.4 if "rayon" in c_ else 0), y, 0, Dr)
            sc = 1 if self.xp < xm else -1
            for k in range(3):
                self.pose("com_comptoir", xm + sc * (.2 + k), y1 - 1.75)
                self.pose(f"com_rayon_curiosites{k}", xm + sc * (.2 + 1.22 * k), y1 - .4)
            self.pose("com_caisse_ancienne", xm + sc * 1.2, y1 - 1.75, 1.08)
            for i, x in enumerate(loin(max(1, int((x1 - x0 - 1.) / 3.2)), x0 + .9, x1 - .9)):
                y = y0 + (2.6 if i % 2 == 0 else 4.4)
                self.pose(f"app_tapis{i % 2}", x, y, .02, math.pi / 2)
                self.pose("com_table_voyance", x, y, .03)
                for t in (0, math.pi):
                    self.pose("app_chaise", x + .92 * math.sin(t), y - .92 * math.cos(t), .03, t + math.pi)
                self.pose("com_lustre2", x, y, H)
                self.lampe(x, y, H - 1.05, .95, 2500)
                self.pose(f"com_table_livres{i % 2}", x, y1 - 3.7, .02)
                self.lampe(x, y1 - 3.6, H - .6, .7, 2600)
        elif g == 9:                                         # antiquaire
            for k in range(int((y1 - y0 - 1.2) / 1.45)):
                y = y0 + 1.1 + 1.45 * k
                for q, (xw, dx, rt) in enumerate(((x0, 1, G), (x1, -1, Dr))):
                    m = (k + q * 2 + self.v) % 5
                    if m == 0:
                        self.pose(f"com_vaisselier{(k + q) % 2}", xw + dx * .48, y, 0, rt)
                    elif m == 2:
                        self.pose("com_horloge", xw + dx * .32, y, 0, rt)
                    else:
                        self.pose(f"com_commode{(k + q) % 3}", xw + dx * .52, y, 0, rt)
                        self.pose("com_miroir_dore" if m == 1 else f"com_tableau{(k + 3 * q) % 8}", xw, y, 1.9, rt)
            sc = 1 if self.xp < xm else -1
            self.pose("com_bureau", xm + sc * .9, y1 - 1.9, .02)
            self.pose("com_caisse_ancienne", xm + sc * .7, y1 - 2.05, .76)
            self.pose(f"com_vaisselier{self.v % 2}", xm + sc * 1.6, y1 - .48)
            self.pose(f"com_tableau{self.v % 8}", xm + sc * .2, y1, 1.8)
            for i, x in enumerate(loin(max(1, int((x1 - x0 - 1.6) / 2.6)), x0 + 1.1, x1 - 1.1)):
                for j, y in enumerate((y0 + 2.6, y0 + 5.6)):
                    self.pose(f"app_tapis{(i + j) % 2}", x, y, .02, math.pi / 2)
                    if (i + j + self.v) % 2:
                        self.pose(f"app_table{(i + j + self.v) // 2 % 2}", x, y, .03, math.pi / 2)
                        for t in (-.68, .68):
                            self.pose(("app_chaise", "app_chaise1")[(i + self.v) % 2], x + t, y, .03, G if t > 0 else -G)
                    else:
                        self.pose(f"com_socle{(i + self.v) % 3}", x, y - .7, .03)
                        for t in (-.55, .55):
                            self.pose(f"app_fauteuil{(i + j + self.v // 2) % 3}", x + t, y + .1, .03, .3 * (1 if t > 0 else -1))
                    self.pose(f"com_lustre{(i + j + self.v) % 3}", x, y, H)
                    self.lampe(x, y, H - 1.05, .85, 2800)
            self.lampe(xm + sc * .9, y1 - 1.3, H - .5, .6, 2900)
        # un peu de vert dans les angles, si la place est libre
        for k, (x, y) in enumerate(((x0 + .4, y0 + .4), (x1 - .4, y0 + .4), (x0 + .4, y1 - .45), (x1 - .4, y1 - .45))):
            if (k + self.v) % 2 and g not in (0, 1):
                self.pose(f"app_plante{(k + self.v) % 3}", x, y, .02)
        self.desordre()
        # vendeur ou vendeuse derrière le comptoir
        c = [o for o in self.obj if o[0].startswith("com_comptoir")] or [o for o in self.obj if o[0] == "com_bureau"]
        caisses = [o for o in self.obj if "caisse" in o[0]]
        loin_caisse = lambda o: min([math.hypot(o[1] - q[1], o[2] - q[2]) for q in caisses] or [9.])
        o = min(c, key=lambda o: (loin_caisse(o) < .62, abs(c.index(o) - len(c) // 2)))              # le plus au milieu, sans la caisse sous les mains
        a = math.radians(o[4])
        self.vendeur = [round(o[1] - .95 * math.sin(a), 3), round(o[2] + .95 * math.cos(a), 3), .02, o[4]]
        self.buts = [(round(o[1] + .55 * math.sin(a), 3), round(o[2] - .55 * math.cos(a), 3))]

    # -------- traces de vie : posées selon la salle, jamais partout ; epure ôte ce qui gêne
    def desordre(self):
        """Cartons, manteau, balai ou escabeau le long des murs du fond ; en dernier, donc premiers ôtés s'ils barrent le passage."""
        r = random.Random(self.v * 7 + 1)
        G, Dr, y1 = math.pi / 2, -math.pi / 2, self.y1
        x, d = self.xp, 1 if self.xp < (self.x0 + self.x1) / 2 else -1
        coin, rc = (self.x0, G) if d > 0 else (self.x1, Dr)                             # l'angle près de la porte de service
        if r.random() < .75:
            self.pose(f"vie_cartons{r.randrange(3)}", *((coin + d * .36, y1 - .42, .0, r.uniform(-.25, .25)) if r.random() < .5 else (x + d * r.uniform(.85, 1.1), y1 - .43, .0, r.uniform(-.2, .2))))
        if r.random() < .7:
            self.pose(f"vie_manteau{r.randrange(3)}", *((x + d * .98, y1, 0, 0) if r.random() < .5 else (coin, y1 - r.uniform(.9, 1.6), 0, rc)))
        if r.random() < .6:
            self.pose(f"vie_balai{int(r.random() < .4)}", coin, y1 - r.uniform(1.0, 2.4), 0, rc)

    SURFACES = (("com_comptoir", 1.08, ((-.3, .2), (.05, .3), (.32, .18)), ("vie_tasse1", "vie_papiers0", "vie_papiers1", "vie_journal0", "vie_tasse0")), ("com_gueridon", .742, ((0, 0),), ("vie_tasse0", "vie_tasse1", "vie_tasse2", "vie_journal1", "vie_echecs")),
                ("com_piano", 1.28, ((-.45, .45), (.4, .42)), ("vie_tasse1", "vie_papiers0")), ("com_vitrine_gateaux", 1.37, ((-.25, .42), (.2, .5)), ("vie_papiers0", "vie_tasse0")), ("com_banc", .482, ((-.35, .0),), ("vie_journal0", "vie_journal1")),
                ("com_table_livres", None, (), ()), ("com_bac_vinyles", None, (), ()))

    def traces(self):
        """Petits objets oubliés sur les meubles gardés, sièges un peu de travers. Le désordre varie d'une salle à l'autre."""
        r = random.Random(self.v * 13 + 5)
        fouillis = r.uniform(.15, .75)
        prises = [(o[1], o[2]) for o in self.obj if "caisse" in o[0]]
        if self.vendeur:                                     # la place où le vendeur travaille reste libre
            a = math.radians(self.vendeur[3])
            prises.append((self.vendeur[0] + .52 * math.sin(a), self.vendeur[1] - .52 * math.cos(a)))
        for o in list(self.obj):
            nom, x, y, z, rot, e = o
            if nom in ("com_chaise", "app_chaise", "app_chaise1", "com_tabouret"):
                o[1], o[2], o[4] = round(x + r.uniform(-.03, .03), 3), round(y + r.uniform(-.03, .03), 3), round(rot + r.gauss(0, 7. if nom != "com_tabouret" else 40.), 1)
                continue
            for quoi, h, places, objets in self.SURFACES:
                if h is None or not nom.startswith(quoi):
                    continue
                a = math.radians(rot)
                for px, py in places:
                    if r.random() > fouillis * (1. if quoi != "com_comptoir" else .5):
                        continue
                    X, Y = x + px * math.cos(a) - py * math.sin(a), y + px * math.sin(a) + py * math.cos(a)
                    if all(math.hypot(X - p, Y - q) > .5 for p, q in prises):
                        prises.append((X, Y))
                        objet = r.choice(objets)
                        if objet not in EMPRISES:        # modèle absent (sans assets/interieurs)
                            continue
                        self.pose(objet, X, Y, z + h, a + (r.uniform(-.5, .5) if objet != "vie_echecs" else 0.))
            if nom in ("app_canape0", "app_canape2") and r.random() < .6:
                a, (py, pz) = math.radians(rot), {"app_canape0": (.70, .93), "app_canape2": (.70, .70)}[nom]
                self.pose(f"vie_plaid{r.randrange(2)}", x + .5 * math.cos(a) - py * math.sin(a), y + .5 * math.sin(a) + py * math.cos(a), z + pz, a)

    # -------- vie : clients, vendeur au travail, sièges et lampes que Camille peut utiliser (touche F)
    REGARDE = (("com_mur_livres", .42, .0), ("com_table_livres", .36, .3), ("com_rayon", .45, .2), ("com_mur_masques", .8, .3), ("com_pochettes", .6, .3), ("com_bac_vinyles", .34, .3), ("com_tableau", 1.25, .25), ("com_vitrine_gateaux", .5, .3),
               ("com_commode", .5, .2), ("com_vaisselier", .6, .2), ("com_gradins_fleurs", .5, .3), ("com_table_chapeaux", .42, .2), ("com_etabli_fleurs", .45, .2), ("com_socle", .7, .0), ("com_comptoir", .42, .1), ("seaux_fleurs", .5, .2))
    ATTENTES = ("idle_neutral_01", "idle_neutral_02", "idle_look_around_02", "idle_waiting_01", "gestic_thoughtful_01")
    ASSISES = {"app_fauteuil0": ((0, .32, .495),), "app_fauteuil1": ((0, .32, .495),), "app_fauteuil2": ((0, .36, .38),), "app_fauteuil3": ((0, .28, .43),), "app_canape0": ((-.5, .32, .47), (.5, .32, .47)),
               "app_canape1": ((-.5, .26, .45), (.5, .26, .45)), "app_canape2": ((-.5, .30, .44), (.5, .30, .44)), "com_banc": ((-.42, 0, .485), (.42, 0, .485)),
               "com_banquette0": ((-.4, .26, .475), (.4, .26, .475)), "com_banquette1": ((-.4, .26, .475), (.4, .26, .475))}

    def monde(self, o, px, py):
        a = math.radians(o[4])
        return o[1] + px * math.cos(a) - py * math.sin(a), o[2] + px * math.sin(a) + py * math.cos(a)

    def vie(self, murs):
        """Clients posés devant ce qu'ils regardent, à une place qu'on atteint en marchant ; chacun compte comme un obstacle : s'il ferme un passage, il s'en va."""
        r, g = random.Random(self.v * 31 + 9), self.genre
        for o in self.obj:
            # canapés exclus : la table basse gêne l'approche, Camille n'arrive pas à s'y asseoir (essai 739 du 23/12)
            for px, py, h in self.ASSISES.get(o[0], ()) if SOIGNES and "canape" not in o[0] else ():
                x, y = self.monde(o, px, py)
                self.sieges.append([round(x, 3), round(y, 3), o[3], o[4], h, "banc" in o[0]])
        # lampes à portée de main : l'interrupteur éteint l'abat-jour et la lumière ; une lumière dont le pied a été ôté s'en va aussi
        pieds = [o for o in self.obj if o[0].startswith(("app_lampadaire", "app_chevet"))]
        self.lampes = [l for l in self.lampes if l[2] > 1.95 or any(math.hypot(o[1] - l[0], o[2] - l[1]) < .5 for o in pieds)]
        for o in pieds:
            k = [i for i, l in enumerate(self.lampes) if l[2] < 1.95 and math.hypot(o[1] - l[0], o[2] - l[1]) < .5]
            if k:
                self.inter.append([o[0], o[1], o[2], 1.4 if "lampadaire" in o[0] else .85, k])
        if g == APPART:
            return
        obstacles = lambda: self.inaccessibles(murs)
        base = obstacles()
        X, Y = self.grille
        atteint = self.vu.copy()
        def proche(x, y):
            d = (X - x) ** 2 + (Y - y) ** 2
            i = np.unravel_index(d.argmin(), d.shape)
            return atteint[i] and d[i] < .02
        def essaie(x, y, rot, clips, genre="debout", d=1.05):
            if abs(x - self.porte) < .8 and y < self.y0 + 1.9:
                return False
            if any(math.hypot(x - q["x"], y - q["y"]) < d for q in self.gens) or (genre == "debout" and not proche(x, y)):
                return False
            self.gens.append(dict(x=round(x, 3), y=round(y, 3), z=.02, rot=round(rot, 1), genre=genre, clips=list(clips), rnd=r.randrange(1 << 16)))
            if len(obstacles()) > len(base) or self.part < .93:
                self.gens.pop()
                return False
            return True
        voulu = r.choice({1: (2, 3, 3), 7: (2, 3, 3), 2: (1, 2, 2), 6: (1, 2, 2), 0: (1, 2, 2), 8: (1, 2, 3)}.get(g, (1, 1, 2)))
        # assis au café, au bar ou chez la voyante : chaise tournée vers sa table
        chaises = [o for o in self.obj if o[0] == "com_chaise" or (g == 0 and o[0].startswith("app_chaise"))]
        r.shuffle(chaises)
        assis = 0
        for o in chaises:
            table = min((q for q in self.obj if "gueridon" in q[0] or "voyance" in q[0]), key=lambda q: math.hypot(q[1] - o[1], q[2] - o[2]), default=None)
            if table is None or math.hypot(table[1] - o[1], table[2] - o[2]) > 1.05 or assis >= {1: 1, 7: 2}.get(g, 1) or len(self.gens) >= voulu:
                continue
            assis += essaie(*self.monde(o, 0, -.02), o[4], ("sit_table_idle_neutral_01", "sit_table_idle_relaxed_01"), "assis", .9)
        cibles = [(o, d, e) for o in self.obj for n, d, e in self.REGARDE if o[0].startswith(n) and not (o[0].startswith("com_comptoir") and g not in (1, 7))]
        r.shuffle(cibles)
        for o, d, e in cibles:
            if len(self.gens) >= voulu:
                break
            x, y = self.monde(o, r.uniform(-e, e), EMPRISES[o[0]][2] - d)
            clips = self.ATTENTES
            if g == 1 and r.random() < .6:
                clips = ("boit_debout",)
            elif g in (0, 2, 5) and r.random() < .35:
                clips = ("photo_telephone", "regarde_telephone")
            elif r.random() < .15:
                clips = ("regarde_telephone",)
            if essaie(x, y, o[4] + 180. + r.uniform(-14, 14), clips) and len(self.gens) < voulu and r.random() < .45:
                q = self.gens[-1]                              # venu à deux : le second se tourne vers le premier
                a, s = math.radians(q["rot"]), r.choice((-1, 1))
                for s in (s, -s):
                    if essaie(q["x"] + s * .78 * math.cos(a) + .1 * math.sin(a), q["y"] + s * .78 * math.sin(a) - .1 * math.cos(a), q["rot"] - s * 62., ("discussion", "discussion_detendue"), "debout", .7):
                        q["rot"] = round(q["rot"] + s * 24., 1)
                        break
        obstacles()

    # -------- contrôle : rien ne dépasse, ne se chevauche ni ne barre le passage
    PRES = (("chaise", "table"), ("chaise", "gueridon"), ("tabouret", "comptoir"), ("comptoir", "comptoir"), ("comptoir", "vitrine"), ("mur_livres", "mur_livres"), ("rayon", "rayon"),
            ("canape", "table_basse"), ("cuisine", "cuisine"), ("banquette", "gueridon"), ("fauteuil", "socle"))

    def rect(self, o):
        """Emprise au sol (4 coins), bas et haut de l'objet o."""
        e, a = EMPRISES[o[0]], math.radians(o[4])
        c, s = math.cos(a), math.sin(a)
        return [(o[1] + c * x - s * y, o[2] + s * x + c * y) for x, y in ((e[0], e[2]), (e[1], e[2]), (e[1], e[3]), (e[0], e[3]))], o[3] + e[4], o[3] + e[5]

    @staticmethod
    def chevauche(P, Q):
        """Profondeur de recouvrement de deux rectangles tournés (0 : disjoints)."""
        m = 9.
        for A in (P, Q):
            for k in (0, 1):
                ux, uy = A[k + 1][0] - A[k][0], A[k + 1][1] - A[k][1]
                n = math.hypot(ux, uy) or 1.
                p, q = [(x * ux + y * uy) / n for x, y in P], [(x * ux + y * uy) / n for x, y in Q]
                m = min(m, min(max(p), max(q)) - max(min(p), min(q)))
        return max(0., m)

    def epure(self):
        x0, x1, y0, y1 = self.x0, self.x1, self.y0, self.y1
        entree = [(self.porte - .62, y0 - .1), (self.porte + .62, y0 - .1), (self.porte + .62, y0 + 1.25), (self.porte - .62, y0 + 1.25)]
        murs = []
        for a, c, e, f, px, py in self.cloisons:
            if px is not None:
                murs += [[(a, c), (px - .45, c), (px - .45, f), (a, f)], [(px + .45, c), (e, c), (e, f), (px + .45, f)]]
                murs_portes = [(px - .45, c - .7), (px + .45, c - .7), (px + .45, f + .7), (px - .45, f + .7)]
            else:
                murs += [[(a, c), (e, c), (e, py - .45), (a, py - .45)], [(a, py + .45), (e, py + .45), (e, f), (a, f)]]
                murs_portes = [(a - .7, py - .4), (e + .7, py - .4), (e + .7, py + .4), (a - .7, py + .4)]
            murs.append(("passage", murs_portes))
        garde, ote = [], 0
        for o in self.obj:
            P, bas, haut = self.rect(o)
            nom = o[0]
            if "tapis" in nom or "rideaux" in nom:
                ok = nom.startswith("app_rideaux") or all(x0 - .02 < x < x1 + .02 and y0 < y < y1 for x, y in P)
            elif bas > 1.95 and "neon" not in nom and "ardoise" not in nom and "miroir" not in nom and "tableau" not in nom:      # au plafond
                ok = x0 + .15 < o[1] < x1 - .15 and y0 < o[2] < y1 and not any(self.chevauche(P, p) > .1 for q, p, b_, h_ in garde if b_ > 1.95 and "lampe" in q + nom)
            elif "caisse" in nom:
                ok = any(("comptoir" in q or "bureau" in q) and self.chevauche(P, p) > .15 for q, p, _, _ in garde)
            else:
                mural = bas > .8
                ok = all(x0 - .07 < x < x1 + .07 and y0 - .3 < y < y1 + .07 for x, y in P)
                if ok and not mural:
                    ok = self.chevauche(P, entree) < .02 and not any(self.chevauche(P, m[1] if m[0] == "passage" else m) > .09 for m in murs)
                elif ok:
                    ok = not any(self.chevauche(P, m) > .08 for m in murs if m[0] != "passage")
                    ok = ok and not (self.xp_reel and self.chevauche(P, [(self.xp - .5, y1 - .1), (self.xp + .5, y1 - .1), (self.xp + .5, y1 + .1), (self.xp - .5, y1 + .1)]) > .02 and bas < 2.2)
                if ok:
                    for q, p, b_, h_ in garde:
                        if "tapis" in q or "rideaux" in q or b_ > haut - .02 or h_ < bas + .02:
                            continue
                        t = .3 if any((a in nom and c in q) or (a in q and c in nom) for a, c in self.PRES) else .05
                        if self.chevauche(P, p) > t:
                            ok = False
                            break
            if ok:
                garde.append((nom, P, bas, haut))
                o.append(1)
            else:
                ote += 1
        self.obj = [o[:6] for o in self.obj if len(o) > 6]
        # on marche de l'entrée jusqu'au comptoir, à la chambre, à la salle de bains : sinon, les pièces d'appoint les plus tardives s'en vont
        for essai in range(14):
            manque = self.inaccessibles([m for m in murs if m[0] != "passage"])
            if not manque:
                break
            k = next((k for k in range(len(self.obj) - 1, -1, -1) if any(m in self.obj[k][0] for m in ("plante", "chaise", "fauteuil", "gueridon", "table", "bureau", "commode", "buffet", "horloge", "vaisselier", "socle", "banc", "tabouret", "seaux", "vie_"))
                      and "table_basse" not in self.obj[k][0] and self.obj[k][3] < .5), None)
            if k is None:
                break
            self.obj.pop(k)
            ote += 1
        poses = {o[0].rstrip("0123456789") for o in self.obj}
        essentiels = ("app_cuisine", "app_lit", "app_baignoire", "app_wc", "app_lavabo", "app_canape", "app_table") if self.genre == APPART else ("com_bureau",) if self.genre == 9 else ("com_comptoir",)
        self.notes = [f"manque {m}" for m in essentiels if not any(p.startswith(m) for p in poses)] + [f"inaccessible {m}" for m in self.inaccessibles([m for m in murs if m[0] != "passage"])]
        self.murs = [m for m in murs if m[0] != "passage"]
        return ote

    def inaccessibles(self, murs, r=.27, pas=.1):
        x0, y0 = self.x0, self.y0
        nx, ny = int((self.x1 - x0) / pas) + 1, int((self.y1 - y0) / pas) + 1
        X, Y = np.meshgrid(x0 + pas * np.arange(nx), y0 + pas * np.arange(ny), indexing="ij")
        libre = (X > x0 + r - .06) & (X < self.x1 - r + .06) & (Y < self.y1 - r)
        for o in self.obj:
            if "tapis" in o[0] or "rideaux" in o[0]:
                continue
            e = EMPRISES[o[0]]
            if o[3] + e[4] > 1.7 or o[3] + e[5] < .3:
                continue
            a = math.radians(o[4])
            u, v = (X - o[1]) * math.cos(a) + (Y - o[2]) * math.sin(a), -(X - o[1]) * math.sin(a) + (Y - o[2]) * math.cos(a)
            libre &= ~((u > e[0] - r) & (u < e[1] + r) & (v > e[2] - r) & (v < e[3] + r))
        for q in self.gens:
            libre &= (X - q["x"]) ** 2 + (Y - q["y"]) ** 2 > (r + .2) ** 2
        for P in murs:
            libre &= ~((X > P[0][0] - r) & (X < P[2][0] + r) & (Y > P[0][1] - r) & (Y < P[2][1] + r))
        i, j = int(round((self.porte - x0) / pas)), 3
        vu = np.zeros_like(libre)
        vu[max(0, i - 1):i + 2, 0:j + 1] = True
        while True:                                          # propagation de proche en proche
            n = vu.copy()
            n[1:] |= vu[:-1]; n[:-1] |= vu[1:]; n[:, 1:] |= vu[:, :-1]; n[:, :-1] |= vu[:, 1:]
            n &= libre | vu
            if (n == vu).all():
                break
            vu = n
        self.vu, self.grille = vu, (X, Y)
        self.part = float(vu.sum() / max(1, libre.sum()))
        res = []
        for x, y in self.buts:
            d = (X - x) ** 2 + (Y - y) ** 2 < .7 ** 2
            if not (vu & d).any():
                res.append((round(x, 1), round(y, 1)))
        return res


# ------------------------------------------------------------------ devantures et vantaux
def devanture(o, teinte, teinte2):
    """Vraie baie à la place du module de la ville : cadre et vitrage du même modèle, sans le faux fond. Rend (cadre, vantaux)."""
    h, w = o["h"], o["w"]
    garde = modules.interior, ouvertures.magasin
    modules.interior = ouvertures.magasin = rien
    vantaux = []
    try:
        if o["vitrine"]:
            b = modules.shop_window(o["nom"])
        elif o.get("fenetre"):
            _, sorte, lw, lh, etat = o["nom"].split("_")
            b = modules.window(sorte, float(lw), float(lh), etat)
        elif o.get("ouvrable"):
            if o["arche"]:
                b = MeshBuf()
                zs = modules.arched(b, w, h, "trim")
                b.box(ID, -w / 2 - .1, w / 2 + .1, -.2, R, -.08, .02, "curb")
                bornes, z1, soub, mat = ((-w / 2 + .06, -.005), (.005, w / 2 - .06)), zs - .05, .78, "trim"
            else:
                b, tr = ouvertures._cadre(w, h)
                b.wall(ID, -w / 2 + .07, w / 2 - .07, tr, h - .07, VERRE, (1, 1, 1), R - .02)
                bornes, z1, soub, mat = ((-w / 2 + .065, -.004), (.004, w / 2 - .065)), tr - .06, .62, "paint"
            for a, c in bornes:
                v = MeshBuf()
                ouvertures.vantail(v, a, c, z1, soub, mat, None, VERRE)
                g = a if a < 0 else c                        # charnière : bord extérieur, nu intérieur
                s = 1 if a < 0 else -1
                v.v = [(s * (x - g), s * (y - R), z) for x, y, z in v.v]
                vantaux.append(dict(b=peint(v, teinte, teinte2), gond=(g, R), sens=s, largeur=c - a, hauteur=z1, poignee=[c - a - .08, -s * .1, 1.02], poignee_int=[c - a - .08, s * .06, 1.02]))
        else:
            b = modules.arch_door() if o["arche"] else ouvertures.porte_vitree()
    finally:
        modules.interior, ouvertures.magasin = garde
    return peint(b, teinte, teinte2), vantaux


def joint(b, m, x, k=1., z=0., y=0., rot=0.):
    """Ajoute le maillage m à b, tourné de rot, décalé de x et y, hauteur multipliée par k."""
    noms = {i: n for n, i in m.mats.items()}
    c, s = math.cos(rot), math.sin(rot)
    b.v.extend((p[0] * c - p[1] * s + x, p[0] * s + p[1] * c + y, p[2] * k + z) for p in m.v)
    b.uv.extend(m.uv); b.col.extend(m.col); b.sizes.extend(m.sizes); b.smooth.extend(m.smooth)
    b.mat.extend(b.mats.setdefault(noms[i], len(b.mats)) for i in m.mat)


def lit_baies(chemin):
    with open(chemin, "rb") as f:
        f.read(8)
        head = json.loads(f.read(struct.unpack("<I", f.read(4))[0]))
        base, res = f.tell(), []
        for m in head["modules"]:
            if m["nom"].startswith(("shop_", "arch_shop", "arch_door", "door", "win_", "carriageway")) and not m["nom"].startswith("dormer"):
                f.seek(base + m["decalage_octets"])
                res += [(m["nom"], r) for r in np.frombuffer(f.read(m["nombre"] * 64), "<f4").reshape(-1, 16)]
    return res


def apercu(sc, S, bid, out):
    """Vue de dessus (sans plafond) et vue depuis la porte, couleurs de sommet, sans matériaux : contrôle du plan seulement."""
    col = bpy.data.collections.new(f"ap{bid}")
    bpy.context.scene.collection.children.link(col)
    faits = {}
    obs = [bpy.data.objects.new("s", bpy.data.meshes[f"salle_{bid}"])]
    for nom, x, y, z, rot, ech in S.obj:
        me = bpy.data.meshes.get(nom)
        if me is None:
            if nom not in faits:
                m = MeshBuf()
                m.box(ID, -.25, .25, -.25, .25, 0, .8, "clothc", "#ff00ff")
                faits[nom] = m.build("boite_" + nom, sc.tmp).data
            me = faits[nom]
        o = bpy.data.objects.new(nom + "_i", me)
        o.location, o.rotation_euler = (x, y, z), (0, 0, math.radians(rot))
        obs.append(o)
    for o in obs:
        col.objects.link(o)
    s = bpy.context.scene
    sc.tmp.hide_render = True
    s.render.engine = "BLENDER_WORKBENCH"
    s.display.shading.light, s.display.shading.color_type, s.display.shading.show_cavity = "STUDIO", "VERTEX", True
    s.render.resolution_x, s.render.resolution_y = 900, 620
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    col.objects.link(cam)
    s.camera = cam
    cam.data.clip_start = .05
    vues = {"haut": ((S.L / 2, S.y1 / 2, 30), (0, 0, 0)), "porte": ((S.porte, .5, 1.65), (math.radians(86), 0, math.radians(18 if S.porte > S.L / 2 else -18))),
            "fond": ((S.L * .5, S.y1 - .7, 1.7), (math.radians(84), 0, math.radians(180)))}
    for v, (p, r) in vues.items():
        cam.location, cam.rotation_euler = p, r
        cam.data.type = "ORTHO" if v == "haut" else "PERSP"
        cam.data.ortho_scale, cam.data.lens = 17, 18
        cam.data.clip_start = 30 - S.H + .45 if v == "haut" else .05
        s.render.filepath = str(out / "apercu" / f"{bid}_{v}.png")
        bpy.ops.render.render(write_still=True)
    bpy.data.collections.remove(col)


def lit_teintes(chemin, noms, rng):
    """Une teinte (tint, tint2, rnd) prise sur une copie de la ville pour chaque module réutilisé."""
    res = {}
    with open(chemin, "rb") as f:
        f.read(8)
        head = json.loads(f.read(struct.unpack("<I", f.read(4))[0]))
        base = f.tell()
        for m in head["modules"]:
            if m["nom"] in noms:
                f.seek(base + m["decalage_octets"] + 64 * rng.randrange(m["nombre"]) + 36)
                res[m["nom"]] = [round(x, 4) for x in struct.unpack("<7f", f.read(28))]
    return res


EMPRISES = {"seaux_fleurs": (-.6, .6, -.35, .35, 0, 1.1),
            **{f"suspension{k}": (-.3, .3, -.3, .3, -1.2, 0) for k in range(3)}}


def baies_facade(B, noms, R16):
    """Façade sur la rue principale : repère, longueur, profondeur, baies du rez-de-chaussée et retraits imposés par les façades voisines (bâtiments d'angle)."""
    V = B["volumes"][0]
    P, E = V["poly"]["pts"], V["poly"]["edges"]
    i = E.index(B["street"])
    p, q = np.array(P[i]), np.array(P[(i + 1) % len(P)])
    L = float(np.linalg.norm(q - p))
    u = (q - p) / L
    v = np.array((-u[1], u[0]))
    F = Frame((float(p[0]), float(p[1]), .16), (float(u[0]), float(u[1])))
    autres = [np.array(x) for k, x in enumerate(P) if k not in (i, (i + 1) % len(P))]
    prof = min(float((x - p) @ v) for x in autres)
    D = R16[:, :2] - p
    S, T = D @ u, D @ v
    pres = np.nonzero((S > -.1) & (S < L + .1) & (np.abs(T) < .25) & (R16[:, 2] < 1.3))[0]
    ops, porches = [], []
    for k in pres:
        nom, r = noms[k], R16[k]
        teintes = dict(teinte=tuple(map(float, r[9:12])), teinte2=tuple(map(float, r[12:15])))
        if nom.startswith("carriageway"):
            porches.append((float(S[k]) - 1.25, float(S[k]) + 1.25))
            continue
        arche, vit = nom.startswith("arch"), "shop" in nom
        if nom.startswith("win_"):
            _, _, lw, lh, _ = nom.split("_")
            bas = float(r[2]) - .16
            ops.append(dict(nom=nom, s=float(S[k]), z=float(r[2]), k=1., w=float(lw), h=float(lh) + bas, bas=bas, arche=False, vitrine=False, fenetre=True, **teintes))
        else:
            ops.append(dict(bas=0., nom=nom, s=float(S[k]), z=float(r[2]), k=float(r[8]), w=float((2.1 if vit else 1.3) if arche else (2. * r[6] if vit else 1.2)),
                            h=(3.25 if arche else 2.95 if vit else 2.85), arche=arche, vitrine=vit, **teintes))
    ops.sort(key=lambda o: o["s"])
    # une autre rue longe un côté : ses vitrines ont leur propre étalage, profond de 1,3 m, qui ne doit pas entrer dans la salle
    retrait = [0., 0.]
    for c, (a, e) in enumerate(((P[(i - 1) % len(P)], P[i]), (P[(i + 1) % len(P)], P[(i + 2) % len(P)]))):
        if E[(i - 1 if c == 0 else i + 1) % len(P)]:
            a, e = np.array(a), np.array(e)
            w = (e - a) / np.linalg.norm(e - a)
            d = R16[:, :2] - a
            k = np.nonzero((np.abs(d @ np.array((-w[1], w[0]))) < .25) & (d @ w > 0) & (d @ w < np.linalg.norm(e - a)) & (R16[:, 2] < 1.3))[0]
            retrait[c] = 1.45 if any("shop" in noms[x] or "ouverte" in noms[x] for x in k) else .5
    return V, F, L, prof, ops, porches, retrait


def vitrines_de_cote(B, noms, R16, F, a, e, L, retrait, y1):
    """Bâtiments d'angle dont la porte est si près du coin que les étalages de l'autre rue entreraient dans la salle (31 en tout) : ces vitrines, sans leur faux fond, vues par transparence.
    Rend [(baie, x, y, rotation)] dans le repère de la salle."""
    P, E = B["volumes"][0]["poly"]["pts"], B["volumes"][0]["poly"]["edges"]
    i, res = E.index(B["street"]), []
    for c, entre in ((-1, retrait[0] - a), (1, retrait[1] - (L - e))):
        rue = E[(i + c) % len(P)]
        if entre < .15 or not rue or rue == B["street"]:
            continue
        _, G, _, _, ops, _, _ = baies_facade(dict(B, street=rue), noms, R16)
        r = G.angle - F.angle
        for o in ops:
            if not o.get("fenetre"):
                q = G.p(o["s"], 0, 0)
                dx, dy = q[0] - F.o[0], q[1] - F.o[1]
                x, y = dx * F.u[0] + dy * F.u[1], -dx * F.u[1] + dy * F.u[0]
                if y - o["w"] / 2 < y1 + .5:                                          # l'étalage est plus large que sa baie
                    res.append((dict(o, ouvrable=False), x, y, r))
    return res


def cadre_salle(L, ops, porches, retrait, large=15.):
    """Part de la façade (a, b) occupée par la salle : ni passage cocher, ni façade latérale, ni baie coupée ; rend aussi la porte d'entrée."""
    portes = [o for o in ops if not o["vitrine"] and not o.get("fenetre")]
    if not portes:
        return None
    for P in sorted(portes, key=lambda o: ("ouverte" not in o["nom"], abs(o["s"] - L / 2))):
        a, b = max(retrait[0], P["s"] - large / 2), min(L - retrait[1], P["s"] + large / 2)
        if b - a < min(L, large) - retrait[0] - retrait[1]:                          # la façade est longue et la porte près d'un bout : on glisse
            a, b = max(retrait[0], min(a, b - large)), min(L - retrait[1], max(b, a + large))
        for c, d in porches:
            if (c + d) / 2 < P["s"]:
                a = max(a, d)
            else:
                b = min(b, c)
        for _ in range(3):
            for o in ops:
                c, d = o["s"] - o["w"] / 2 - .14, o["s"] + o["w"] / 2 + .14
                if o is P:
                    continue
                if c < a < d - .0:
                    a = d if (c + d) / 2 < P["s"] else a
                if c < b < d:
                    b = c if (c + d) / 2 > P["s"] else b
        a, b = min(a, P["s"] - P["w"] / 2 - .2), max(b, P["s"] + P["w"] / 2 + .2)
        if a >= -.01 and b <= L + .01 and b - a > 3.6:
            return max(0., a), min(L, b), P
    return None


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    val = lambda n, d=None: next((a.split("=", 1)[1] for a in args if a.startswith(n + "=")), d)
    ville = Path(next((a for a in args if not a.startswith("--")), RACINE / "out" / "vieux_carre")).resolve()
    out = ville / "unreal" / "commerces"
    out.mkdir(parents=True, exist_ok=True)
    part, parts = map(int, val("--part", "0/1").split("/"))
    voulus = {int(x) for x in val("--ids", "").split(",") if x}
    controle = "--controle" in args                          # placement et contrôles seuls, aucun fichier
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = export_unreal.Scene()
    city = json.loads((ville / "city.json").read_text(encoding="utf-8"))
    baies = [(n, r) for n, r in lit_baies(ville / "unreal" / "instances.bin") if not n.endswith("__verre")]
    noms_b, R16 = [n for n, _ in baies], np.array([r for _, r in baies])
    try:
        vieux = {}
        for f in sorted(out.glob("manifest*.json")):
            vieux.update(json.loads(f.read_text(encoding="utf-8"))["maillages"])
    except Exception:
        vieux = {}
    man = {"format": "commerces/2", "unites": "m, repère Blender ; angles en degrés", "maillages": {}, "salles": []}
    ecrits = 0

    def ecrit(nom, b, collision, partage=False):
        nonlocal ecrits
        g = b.b if isinstance(b, CM.Meuble) else b
        fp = f"{zlib.crc32(repr((g.v, g.uv, g.col, g.sizes, g.mat, g.smooth, list(g.mats)) + ((b.cle(),) if g is not b else ())).encode()):08x}"
        if partage:                                          # même géométrie, même maillage : les vantaux se ressemblent d'une maison à l'autre
            nom += fp
        if nom in man["maillages"]:
            return nom
        man["maillages"][nom] = {"empreinte": fp, "materiaux": list(b.mats), "collision": collision, "faces": len(b.sizes)}
        if controle:
            return nom
        for m in b.mats:
            if m not in bpy.data.materials:
                bpy.data.materials.new(m)
        if vieux.get(nom, {}).get("empreinte") != fp or not (out / f"{nom}.fbx").exists() or "--apercu" in args:
            ob = b.build(nom, sc.tmp)
            o2 = sc.copie(ob, nom + "_x", monde=False) or ob
            bpy.context.view_layer.update()
            sc.fbx(o2, out / f"{nom}.fbx")
            ecrits += 1
            if "--apercu" not in args:                       # deux mille salles : ne rien garder en mémoire
                for x in {ob, o2}:
                    me = x.data
                    bpy.data.objects.remove(x)
                    if me and not me.users:
                        bpy.data.meshes.remove(me)
        return nom

    for nom, f in MEUBLES.items():
        b = f()
        m = b if isinstance(b, CM.Meuble) else None
        b = CM.matieres(peint(m.b if m else b))
        X = m.sommets() if m else np.array(b.v)
        EMPRISES[nom] = (*np.stack((X.min(0), X.max(0)), 1).round(3).ravel().tolist(),)
        if part == 0 or "--apercu" in args:
            ecrit(nom, m or b, "boite" if any(k in nom for k in SOLIDES) else "aucune")
    sans, notes, bilan = [], [], {}
    for n, B in enumerate(city["buildings"]):
        if n % parts != part or (voulus and B["id"] not in voulus):
            continue
        if B["street"] not in B["volumes"][0]["poly"]["edges"]:
            sans.append((B["id"], "sans rue"))
            continue
        V, F, L, prof, ops, porches, retrait = baies_facade(B, noms_b, R16)
        c = cadre_salle(L, ops, porches, retrait, 15. if any(o["vitrine"] for o in ops) else 10.5)
        if c is None:
            sans.append((B["id"], "sans porte ou trop étroit"))
            continue
        a, e, principale = c
        ops = [dict(o, s=o["s"] - a) for o in ops if a - .01 <= o["s"] - o["w"] / 2 and o["s"] + o["w"] / 2 <= e + .01]
        if e - a < 4.6 and not any(o["vitrine"] for o in ops):
            sans.append((B["id"], "logement trop étroit"))
            continue
        L0 = L
        F, L = F.at(a), e - a
        vitrines = [o["nom"] for o in ops if o["vitrine"]]
        genre = int("".join(x for x in vitrines[0].replace("arch_shop", "").replace("shop_", "") if x.isdigit())) if vitrines else APPART
        s0 = principale["s"] - a
        for o in ops:
            o["ouvrable"] = abs(o["s"] - s0) < .01 and not o.get("fenetre") and not o["vitrine"]
        S = Salle(B, genre, F, L, prof, V["ground_h"], [dict(o, h=o["h"] * o["k"]) for o in ops])
        S.H = max(S.H, max(o["h"] * o["k"] for o in ops) + .12)
        S.coque()
        S.meubles()
        ote = S.epure()
        S.traces()
        S.vie(S.murs)
        if any(n.startswith("inaccessible") for n in S.notes) < bool(S.inaccessibles(S.murs)):
            S.notes.append("clients genants")
        if S.notes:
            notes.append((B["id"], GENRES_TOUS[genre], round(L, 1), S.notes))
        x = bilan.setdefault(GENRES_TOUS[genre], [0, 0, 0, 9e9, 0])
        x[0] += 1; x[1] += len(S.obj); x[2] += ote; x[3] = min(x[3], S.part); x[4] += len(S.b.sizes)
        fiche = dict(id=B["id"], genre=GENRES_TOUS[genre], rue=B["street"], origine=[float(q) for q in F.o], angle=math.degrees(F.angle), largeur=L, profondeur=S.y1, hauteur=S.H,
                     porte=[s0, 0., 0.], objets=S.obj, lampes=S.lampes, vendeur=S.vendeur, gens=S.gens, sieges=S.sieges, interrupteurs=S.inter, vantaux=[], remplace=[[o["nom"], round(o["s"], 3)] for o in ops])
        for o in ops:
            m, vs = devanture(o, o["teinte"], o["teinte2"])
            joint(S.b, CM.protege(m), o["s"], o["k"], o["bas"])
            for t, w in zip("ab", vs):
                w["b"].v = [(x_, y_, z_ * o["k"]) for x_, y_, z_ in w["b"].v]
                fiche["vantaux"].append(dict(nom=f"porte_com{B['id']}_{t}", maillage=ecrit("vantail_", w["b"], "boite", True), gond=[o["s"] + w["gond"][0], w["gond"][1], 0.], sens=w["sens"],
                                             largeur=w["largeur"], hauteur=w["hauteur"] * o["k"], poignee=w["poignee"], poignee_int=w["poignee_int"]))
        for o, x_, y_, r_ in vitrines_de_cote(B, noms_b, R16, F, a, e, L0, retrait, S.y1):
            joint(S.b, CM.protege(devanture(o, o["teinte"], o["teinte2"])[0]), x_, o["k"], o["bas"], y_, r_)
            fiche["remplace"].append([o["nom"], round(x_, 3), round(y_, 3)])
            fin, c_ = y_ + o["w"] / 2 + .15, 1 if x_ < L / 2 else -1
            if fin > S.y1 + .05:                             # la baie dépasse le mur du fond : panneaux sombres derrière sa vitre, hors de la salle
                p, q = sorted((x_ + c_ * .5, x_ + c_ * .52))
                S.b.box(ID, p, q, S.y1 + .03, fin, 0., S.H, "trimc", "#3a352e")
                p, q = sorted((x_ + c_ * .12, x_ + c_ * .52))
                S.b.box(ID, p, q, fin, fin + .02, 0., S.H, "trimc", "#3a352e")
        ecrit(f"salle_{B['id']}", CM.libere(CM.matieres(peint(S.b))), "complexe")
        man["salles"].append(fiche)
        if voulus:
            print(f"[commerces] {B['id']} {GENRES_TOUS[genre]} : {L:.1f} x {S.y1:.1f} m, {len(S.obj)} meubles ({ote} ôtés), {len(S.lampes)} lampes, {len(S.gens)} clients ({sum(q['genre'] == 'assis' for q in S.gens)} assis), {len(S.sieges)} sièges, {len(S.inter)} interrupteurs, {len(S.b.sizes)} faces, libre {S.part:.2f}")
        if "--apercu" in args:
            apercu(sc, S, B["id"], out)
    for g, (n, o, t, m, f) in sorted(bilan.items()):
        print(f"[commerces] {g} : {n} salles, {o / n:.0f} meubles, {t / n:.1f} ôtés, {f / n:.0f} faces, part accessible au moins {m:.2f}")
    print("[commerces] sans salle :", sans)
    print("[commerces] à revoir :", len(notes), notes[:12])
    noms = {o[0] for s_ in man["salles"] for o in s_["objets"]} - set(MEUBLES)
    man["textures"] = CM.TEXTURES                            # images des modèles, par emplacement ph_*
    man["teintes"] = lit_teintes(ville / "unreal" / "instances.bin", noms, random.Random(7))
    manque = noms - set(man["teintes"])
    if manque:
        raise SystemExit(f"[commerces] modules absents de la ville : {sorted(manque)}")
    if controle:
        return
    (out / ("manifest.json" if parts == 1 else f"manifest_{part}.json")).write_text(json.dumps(man, ensure_ascii=False), encoding="utf-8")
    print(f"[commerces] {len(man['maillages'])} maillages, {ecrits} FBX écrits")


if __name__ == "__main__":
    main()
