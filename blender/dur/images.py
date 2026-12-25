"""Images d'examen dures (rendus Cycles) : blender -b --factory-startup -P blender/dur/images.py -- [noms...]
Les documents à plat (billet, registre) sont faits par tools/dur_images.py."""
import math
import random
import sys
import time
import traceback
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path += [str(ICI), str(ICI.parent), str(ICI.parent.parent)]

import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import betes  # noqa: E402
import details  # noqa: E402
import lib  # noqa: E402
import salles  # noqa: E402

V = Vector
CHAUD, FROID = (1.0, .60, .28), (.55, .66, 1.0)


def chemin(histoire, nom):
    d = lib.HISTOIRES / histoire / "images"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{nom}.png"


def rendre(histoire, nom, cam, vise, focale, lumieres, taille=(1140, 900), flou=None, expo=0.0, sol=None):
    if not (lib.HISTOIRES / histoire / "histoire.json").exists():          # histoire retirée
        return
    lib.studio(cam, vise, chemin(histoire, nom), focale=focale, taille=taille, lumieres=lumieres, samples=96, flou=flou, exposition=expo, sol=sol)


def table_bois(z=0.0, teinte=(.7, .52, .38)):
    m = lib.tex_matiere("table_img", "dark_wood", teinte, .4)
    return lib.cube("table", (1.6, 1.2, .04), (0, 0, z - .021), m)


def assiette():
    salles.assiette_pieces()
    table_bois()
    rendre("ragout", "assiette_dure", (.015, -.155, .175), (.010, -.008, .014), 70,
           [((-.30, -.10, .30), 3.0, CHAUD, .05), ((.25, .20, .20), .7, FROID, .15)], flou=.9)


def marmite():
    salles.marmite()
    table_bois()
    rendre("ragout", "marmite_dure", (.03, -.30, .60), (-.005, .02, .20), 62,
           [((-.45, -.15, .70), 9.0, CHAUD, .06), ((.40, .25, .55), 2.0, FROID, .25)])


def robes():
    """Trois robes jaunes pliées, un prénom brodé sur chacune, des cheveux pris dans un bouton."""
    rng = random.Random(3)
    fil = lib.matiere("broderie_rouge", teinte=(.16, .006, .012), rug=.4)
    nacre = lib.matiere("nacre", teinte=(.72, .70, .66), rug=.12)
    obs = []
    for i, (nom, x) in enumerate((("Lottie", -.36), ("Camélia", .0), ("Odile", .36))):
        def f(P, i=i):
            C = np.tile((.78, .50, .06), (len(P), 1)) * (.86 + .28 * lib.bruit(P * (1, 1, 1), 700, i))[:, None]
            C = lib.mel(C, (.45, .26, .05), lib.lisse(lib.fbm(P, 9, i + 2), .52, .72) * .7)
            if i:
                C = lib.mel(C, (.20, .03, .012), lib.lisse(lib.fbm(P, 13, i + 7), .62 - .03 * i, .66) * .85)
            return C
        tissu = lib.matiere(f"robe{i}", lib.texture(f"robe{i}", 768, f, .5, i), rug=.75)
        for k in range(4):                                   # les plis empilés
            o = lib.cube("pli", (.30 - .006 * k, .36 - .012 * k, .016), (x + rng.uniform(-.004, .004), rng.uniform(-.006, .006), .010 + .0165 * k), tissu, biseau=.0075, segments=4)
            obs.append(o)
        z = .068
        for s in (1, -1):                                    # le col
            pts = [(x, .075, z + .006), (x + s * .045, .150, z + .008), (x + s * .095, .140, z + .004), (x + s * .040, .085, z + .006)]
            obs.append(lib.tube("col", lib.courbe(pts + [pts[0]], 32), .006, tissu, n=8))
        obs.append(lib.tube("couture", [(x, .075, z), (x, -.165, z)], .0022, tissu, n=6))
        for y in (.045, -.02, -.085):
            obs.append(lib.revolution("bouton", [(0, 0), (.0105, 0), (.011, .004), (.006, .006), (0, .005)], nacre, 20, (x + .0, y, z)))
        salles.texte(nom, .042, (x - .012, -.125, z + .004), fil, rot=(0, 0, rng.uniform(-.08, .08)), police="C:/Windows/Fonts/segoesc.ttf")
    cheveu = lib.matiere("cheveu_roux", teinte=(.11, .035, .010), rug=.25)
    salles.cheveux((.36, .045, .0755), 22, .15, cheveu, 8, 0, .00028)
    salles.cheveux((.36, .046, .0755), 9, .09, cheveu, 12, 0, .00028)
    details.flaque((.335, .038, .0745), .006, 2, .001, betes.chair(0), 16, .7)
    table_bois(0, (.5, .36, .26))
    rendre("ragout", "robes_dures", (.10, -.52, .80), (.04, -.015, .05), 52,
           [((-.8, -.3, .9), 14.0, CHAUD, .12), ((.6, .5, .7), 4.0, FROID, .4)])


def alliances():
    """La boîte où elle garde tout."""
    rng = random.Random(11)
    bois_ = lib.tex_matiere("boite", "dark_wood", (.9, .6, .42), .25)
    velours = lib.tex_matiere("velours_boite", "velour_velvet", (.14, .02, .03), .95)
    lib.cube("fond", (.26, .18, .012), (0, 0, .006), velours)
    for x, y, lx, ly in ((0, .096, .284, .014), (0, -.096, .284, .014), (.135, 0, .014, .19), (-.135, 0, .014, .19)):
        lib.cube("bord", (lx, ly, .045), (x, y, .022), bois_, biseau=.004)
    or_ = lib.matiere("or", teinte=(.95, .66, .26), rug=.18, metal=1.0)
    argent = lib.matiere("argent", teinte=(.62, .60, .55), rug=.22, metal=1.0)
    for i in range(34):
        p = (rng.uniform(-.105, .075), rng.uniform(-.065, .065), .0145 + .004 * (i % 4))
        salles.anneau(p, rng.uniform(.0085, .0112), rng.uniform(.0014, .0024), or_ if i % 4 else argent, (rng.uniform(-.5, .5), rng.uniform(-.5, .5), 0))
    perle = lib.matiere("perle", teinte=(.80, .76, .70), rug=.08)
    for i in range(9):
        p = V((rng.uniform(-.10, .09), rng.uniform(-.06, .06), .026))
        lib.tube("crochet", lib.courbe([p, p + V((.004, .010, .002)), p + V((.010, .006, 0))], 10), .0006, or_, n=5)
        lib.patate("pendant", tuple(p + V((0, -.006, 0))), (.0048, .0062, .0048), perle if i % 2 else or_, i, .03, 2, 3)
    # la montre d'homme, arrêtée
    cadran = lib.matiere("cadran_m", teinte=(.72, .68, .56), rug=.3)
    noir = lib.matiere("encre", teinte=(.012, .008, .016), rug=.6)
    c = V((.075, -.02, .020))
    lib.revolution("boitier", [(0, 0), (.030, 0), (.033, .006), (.031, .012), (.027, .013), (.027, .009), (0, .009)], argent, 48, tuple(c))
    lib.revolution("cadran", [(0, .0095), (.0268, .0095)], cadran, 48, tuple(c))
    for i in range(12):
        a = i * math.tau / 12
        lib.tube("heure", [c + V((math.sin(a) * .020, math.cos(a) * .020, .0102)), c + V((math.sin(a) * .0245, math.cos(a) * .0245, .0102))], .0006, noir, n=4)
    lib.tube("h", [c + V((0, 0, .0108)), c + V((.010, -.009, .0108))], .0012, noir, n=6)
    lib.tube("m", [c + V((0, 0, .0112)), c + V((-.004, .021, .0112))], .0008, noir, n=6)
    for s in (1, -1):
        lib.cube("bracelet", (.022, .055, .004), tuple(c + V((0, s * .052, -.003))), lib.tex_matiere("cuir_m", "brown_leather", (.35, .2, .12), .5), biseau=.0015)
    # et ce qu'on ne devrait pas garder
    email = lib.matiere("dent", teinte=(.66, .55, .33), rug=.2)
    for i in range(5):
        p = (-.085 + .013 * i + rng.uniform(-.003, .003), -.062 + rng.uniform(-.006, .006), .017)
        lib.patate("dent", p, (.0046, .0042, .0078), email, i, .35, 2, 3, rot=(1.4, rng.uniform(-1, 1), rng.uniform(-2, 2)))
    salles.ongle((.02, .058, .016), 1.1, .9, True)
    salles.cheveux((-.11, .045, .022), 26, .09, lib.matiere("meche_blonde", teinte=(.36, .24, .09), rug=.3), 5, 0, .0002)
    table_bois(0, (.45, .32, .24))
    rendre("ragout", "alliances_dures", (.02, -.25, .33), (.0, -.008, .015), 62,
           [((-.35, -.10, .40), 3.5, CHAUD, .06), ((.30, .20, .30), 1.0, FROID, .2)], flou=1.4)


def vestiaire():
    obs, rep = betes.vestiaire()
    rendre("betes_arceneaux", "vestiaire", (.12, -1.75, 1.42), (-.06, 0, 1.18), 50,
           [((-1.1, -1.0, 1.95), 24, (1.0, .62, .3), .10), ((1.3, -.9, 1.0), 4, FROID, .7)], taille=(1140, 960))


def alcide():
    import gisants
    obs, rep = gisants.alcide()
    lib.cube("mur", (4, .1, 3), (0, .75, 1.5), lib.tex_matiere("platre", "damaged_plaster", (.22, .19, .15), .8))
    cam, vise = rep["vues"][1][0], rep["vues"][1][1]
    n = (V(cam) - V(vise)).normalized()
    rendre("bienfaitrice", "alcide_dur", tuple(V(vise) + n * .66 + V((0, 0, .02))), tuple(V(vise) + V((0, 0, -.04))), 62,
           [(tuple(V(vise) + V((-.55, -.35, .25))), 6, CHAUD, .07), (tuple(V(vise) + V((.6, .1, .35))), 2.0, FROID, .3)], sol=0.0)


def tasse():
    """Ce qui reste au fond de la tasse."""
    faience = lib.matiere("faience", teinte=(.70, .66, .55), rug=.08, spec=.6)
    the = lib.matiere("tisane", teinte=(.09, .045, .010), rug=.03)
    poudre = lib.matiere("poudre", teinte=(.82, .82, .80), rug=.9)
    lib.revolution("soucoupe", [(0, .004), (.045, .004), (.072, .016), (.076, .016), (.074, .019), (.046, .010), (0, .010)], faience, 56)
    lib.revolution("tasse", [(0, .010), (.026, .010), (.036, .024), (.048, .078), (.050, .080), (.047, .082), (.044, .078), (.033, .028), (.022, .019), (0, .019)], faience, 56)
    lib.tube("anse", lib.courbe([(.046, 0, .070), (.072, 0, .066), (.070, 0, .040), (.039, 0, .032)], 24), .0052, faience, n=10)
    salles.anneau((0, 0, .0805), .0488, .0008, lib.matiere("or", teinte=(.95, .66, .26), rug=.18, metal=1.0))
    lib.revolution("fond_the", [(0, .025), (.031, .025)], the, 40)
    rng = random.Random(4)
    for i in range(260):                                    # le dépôt blanc qui n'a pas fondu
        a, r = rng.uniform(0, math.tau), abs(rng.gauss(0, .012))
        x, y = .006 + r * math.cos(a), -.004 + r * math.sin(a)
        if math.hypot(x, y) < .029:
            lib.patate("grain", (x, y, .0253), (rng.uniform(.0006, .0022),) * 2 + (.0006,), poudre, i, .4, 3, 1)
    for i in range(70):
        a = rng.uniform(.2, 2.4)
        lib.patate("trace", (.0335 * math.cos(a) * 1.0, .0335 * math.sin(a), .030 + rng.uniform(0, .010)), (.0012, .0012, .0007), poudre, i, .4, 3, 1)
    rouge = lib.matiere("rouge_levres", teinte=(.22, .012, .02), rug=.25)
    for i in range(26):
        a = -1.9 + .022 * i
        lib.tube("levre", [(.0492 * math.cos(a), .0492 * math.sin(a), .081), (.0478 * math.cos(a), .0478 * math.sin(a), .072 + rng.uniform(-.003, .003))], .0011, rouge, n=4)
    argent = lib.matiere("argent", teinte=(.55, .53, .48), rug=.2, metal=1.0)
    lib.tube("cuillere", [(.10, -.055, .006), (.065, -.035, .016), (.052, -.028, .018)], [.004, .0026, .003], argent, n=10)
    lib.patate("cuilleron", (.040, -.022, .018), (.016, .011, .0032), argent, 1, .02, 2, 4, rot=(0, .1, -.5))
    lib.patate("poudre_c", (.039, -.021, .021), (.0095, .0065, .0022), poudre, 2, .5, 4, 3, rot=(0, .1, -.5))
    ambre = lib.matiere("flacon", teinte=(.32, .11, .012), rug=.04, genre="verre", alpha=.3)
    lib.revolution("flacon", [(0, 0), (.019, 0), (.021, .006), (.021, .060), (.008, .072), (.008, .084), (.010, .086)], ambre, 32, (-.085, .02, 0))
    etiq = lib.matiere("etiquette", teinte=(.70, .64, .50), rug=.7)
    lib.cube("etiq", (.030, .002, .026), (-.085, -.002, .034), etiq)
    salles.texte("A.\n10 gouttes", .0068, (-.085, -.0035, .034), salles.encre())
    lib.revolution("bouchon_f", [(0, 0), (.011, 0), (.011, .014), (0, .015)], lib.matiere("noir_b", teinte=(.008, .007, .006), rug=.3), 24, (-.128, -.02, 0))
    table_bois(0, (.5, .36, .26))
    rendre("bienfaitrice", "tasse_dure", (-.015, -.20, .25), (-.012, -.008, .030), 62,
           [((-.30, -.05, .30), 2.6, CHAUD, .05), ((.25, .20, .22), .8, FROID, .15)], flou=1.2)


TOUTES = {"assiette": assiette, "marmite": marmite, "robes": robes, "alliances": alliances, "vestiaire": vestiaire, "alcide": alcide, "tasse": tasse}

noms = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for n in noms or list(TOUTES):
    t = time.time()
    try:
        lib.vider()
        TOUTES[n]()
        print(f"[dur] image {n} faite en {time.time() - t:.0f} s", flush=True)
    except Exception:
        traceback.print_exc()
