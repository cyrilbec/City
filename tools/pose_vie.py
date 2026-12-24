"""Gestes de la vie du quartier : vingt clips (gobelet, téléphone, éventail, danses, balcon, chien...) composés sur les clips Rocketbox des passants, pour les deux squelettes.

blender -b --factory-startup --python-exit-code 1 -P tools/pose_vie.py -- [clips séparés par des virgules, défaut : tous] [--sexe F] [--images DOSSIER] [--verifie] [--ecrit] [--cache DOSSIER]
  --images   planche de contrôle par clip : <dossier>/<clip>.png (homme en haut, femme en bas ; quatre instants de face, quatre de profil)
  --verifie  contrôles par calcul : boucle, pieds, portée des bras, mains dans le corps (table à l'écran)
  --ecrit    FBX dans out/vieux_carre/passants/Animations/<F|M>, inventaire out/vieux_carre/passants/clips_vie.json et table unreal/VieuxCarre/Data/clips_vie.json

Méthode : bas du corps et respiration viennent d'un clip Rocketbox (fenêtre refermée sur elle-même, pieds verrouillés par cinématique inverse) ; bras et mains sont menés par l'objet
ou par un point du corps (bouche, front, garde-corps) ; les doigts se referment sur l'objet jusqu'au contact. Tout est périodique : la dernière image est la copie de la première.
Les danses durent 24 temps en 349 intervalles, comme les clips des musiciens (`pose_musiciens.py`) : lancées ensemble, elles restent en mesure.
"""
import json
import math
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from squelette_vie import *  # noqa: E402,F403
import squelette_vie as S  # noqa: E402
import objets_tenus as O  # noqa: E402

DATA = ROOT / "unreal" / "VieuxCarre" / "Data" / "clips_vie.json"
SOL = {}
UN = lambda an: np.ones(an.n + 1)


# ------------------------------------------------------------------ points du corps
ANCRES = {"epaule_d": "R UpperArm", "epaule_g": "L UpperArm", "buste": "Spine2", "tete": "Head", "bassin": "Pelvis", "cou": "Neck"}


def ech(an, bras=True):
    return 1. if an.sq.g == "M" else (.9 if bras else .955)


def point(an, ancre, d):
    """Point du monde [f, 3] : tête de l'os `ancre` + décalage `d` (mètres, taille d'un homme) dans les axes de cet os au repos (x : gauche du corps, -y : devant, z : haut).
    `monde` : point fixe. `bouche`, `front`, `oeil` : points du visage, qui suivent la tête."""
    sq = an.sq
    if ancre == "monde":
        return np.tile(np.asarray(d, float), (an.n + 1, 1))
    if ancre in ("bouche", "front", "oeil"):
        k = sq.i["Head"]
        ref = {"bouche": (sq.Hr[sq.i["MUpperLip"]] + sq.Hr[sq.i["MBottomLip"]]) / 2 + A(0, -.006, 0), "oeil": (sq.Hr[sq.i["REye"]] + sq.Hr[sq.i["LEye"]]) / 2,
               "front": (sq.Hr[sq.i["RInnerEyebrow"]] + sq.Hr[sq.i["LInnerEyebrow"]]) / 2 + A(0, .004, .035)}[ancre] - sq.Hr[k]
        return an.h("Head") + np.einsum("fij,j->fi", an.R[:, k], sq.Rr[k].T @ (ref + np.asarray(d, float)))
    k = sq.i[ANCRES[ancre]]
    rot_ = sq.i["Spine2"] if ancre.startswith("epaule") else k       # l'épaule porte la position, le buste l'orientation
    e = ech(an, ancre.startswith("epaule"))
    return an.H[:, k] + np.einsum("fij,j->fi", an.R[:, rot_], sq.Rr[rot_].T @ (np.asarray(d, float) * e))


def dirs(an, v, os_="Spine2"):
    """Direction donnée dans les axes du corps au repos -> monde."""
    k = an.sq.i[os_]
    return np.einsum("fij,...j->fi", an.R[:, k], np.broadcast_to(np.asarray(v, float) @ an.sq.Rr[k], (3,))) if np.ndim(v) == 1 else np.einsum("fij,fj->fi", an.R[:, k], np.asarray(v) @ an.sq.Rr[k])


def dans_buste(an, W):
    k = an.sq.i["Spine2"]
    return np.einsum("fji,fj->fi", an.R[:, k], W - an.H[:, k])


def du_buste(an, p):
    k = an.sq.i["Spine2"]
    return an.H[:, k] + np.einsum("fij,fj->fi", an.R[:, k], p)


def image(an, t):
    return int(round((t * FPS) % an.n))


def trajet(an, cles, s=2.2):
    """Trajet d'un point par des clés [(t, ancre, décalage)] : interpolé dans les axes du buste, donc entraîné par lui."""
    return du_buste(an, courbe([(t, dans_buste(an, point(an, a, d))[image(an, t)]) for t, a, d in cles], an.n, an.n / FPS, s))


def orient(an, cles, s=2.2, monde=False):
    """Orientation par des clés [(t, première direction, direction d'appoint)] dans les axes du corps : rend deux suites de directions du monde."""
    T = an.n / FPS
    a = courbe([(t, unit(A(*x))) for t, x, _ in cles], an.n, T, s)
    b = courbe([(t, unit(A(*y))) for t, _, y in cles], an.n, T, s)
    return (a, b) if monde else (dirs(an, a), dirs(an, b))


def main_libre(an, c, W, f, n, coude, u=1., **k):
    """Bras mené par la main : poignet W, doigts vers `f`, paume tournée vers `n` (suites du monde)."""
    s = 1 if c == "L" else -1
    f = unit(np.broadcast_to(f, (an.n + 1, 3)))
    n = unit(n - f * (n * f).sum(-1, keepdims=True))
    M = np.stack([f, np.cross(n, f) * s, n], -1)
    return an.bras(c, W, M, dirs(an, coude) if np.ndim(coude) == 1 else coude, u, **k)


def tient(an, c, prise, Po, z, y, coude, u=1., **k):
    """Bras mené par l'objet : son origine passe en `Po`, son axe z suit `z`, sa face y regarde vers `y` ; la prise (matrice de l'objet dans les axes de la main) donne la main."""
    z = unit(np.broadcast_to(z, (an.n + 1, 3)))
    y = unit(y - z * (y * z).sum(-1, keepdims=True))
    Ro = np.stack([np.cross(y, z), y, z], -1)
    M = Ro @ prise["M"][:3, :3].T
    W = Po - np.einsum("fij,j->fi", M, prise["M"][:3, 3])
    an.bras(c, W, M, dirs(an, coude) if np.ndim(coude) == 1 else coude, u, **k)
    an.doigts(c, prise["doigts"], u)
    an.objet = (c, prise)
    return an


def place_objet(an):
    """Matrices du monde de l'objet, d'après la main."""
    c, pr = an.objet
    M = an.main(c)
    return M @ pr["M"][:3, :3], an.h(c + " Hand") + np.einsum("fij,j->fi", M, pr["M"][:3, 3])


# ------------------------------------------------------------------ prises : place de l'objet dans la main (axes : doigts, côté de l'index, sortie de la paume ; origine au poignet)
PAUME = {"M": .0185, "F": .0155}


def arbre(nom):
    o = O.construit(nom)
    o.data.calc_loop_triangles()
    t = BVHTree.FromPolygons([v.co.copy() for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons])
    bpy.data.objects.remove(o)
    return t


def _prise(sq, c, nom, z, y, centre, ouvert, pouce, maxi=(80, 100, 65), doigts_=(1, 2, 3, 4), jeu=.0005):
    """`z`, `y` : axes de l'objet en coordonnées de la main (doigts, index, paume) ; `centre` : son origine ; `pouce` : où va la pulpe du pouce."""
    s = 1 if c == "L" else -1
    k = 1. if sq.g == "M" else .955
    z = unit(A(*z))
    y = A(*y)
    y = unit(y - z * (z @ y))
    # les axes (doigts, index, paume) sont directs pour la main gauche, indirects pour la droite : on passe par l'os
    B = sq.base_main[c]
    zo, yo = B @ z, B @ y
    Ro = np.stack([np.cross(yo, zo), yo, zo], -1)
    M4 = np.eye(4)
    M4[:3, :3], M4[:3, 3] = Ro, B @ (A(*centre) * A(k, k, 1))
    r, e = ferme(sq, c, arbre(nom), M4, ouvert, maxi, doigts_, B @ (A(*pouce) * A(k, k, 1)) if pouce is not None else None, jeu, plein=nom not in ("eventail", "appareil_photo"))
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = B.T @ Ro, B.T @ M4[:3, 3]
    print("INFO prise", sq.g, c, nom, "écarts des doigts (mm ; 0 : pouce)", e)
    return {"M": m, "os": M4, "doigts": r, "nom": nom}


def prises(sq):
    p = PAUME[sq.g]
    ouvert = plis(sq, "R", (0, 0, 0), pouce=((0, 0, 0), (0, 0), 0))
    d = {
        # gobelet : l'axe suit le côté de l'index, la paume contre la paroi ; pouce de l'autre côté
        "gobelet": _prise(sq, "R", "gobelet", (.10, 1, .02), (0, 0, 1), (.078, .008 if sq.g == "M" else .022, p + .0375), ouvert, (.060, .030, p + .079)),
        # téléphone lu d'une main : le dos sur les doigts, le bord dans la paume, l'écran vers la sortie de la paume ; le pouce passe sur l'écran
        "telephone": _prise(sq, "R", "telephone", (.50, .86, -.05), (0, 0, 1), (.082, .022, p + .0085), ouvert, (.078, .000, p + .021), maxi=(50, 95, 60)),
        # même téléphone tenu du bout des doigts, bras tendu (autoportrait, photo) : plus haut dans la main, pouce au bord
        "photo": _prise(sq, "R", "telephone", (.30, .95, -.05), (-.18, 0, 1), (.088, .034, p + .017), ouvert, (.070, .010, p + .028), maxi=(55, 95, 60)),
        "eventail": _prise(sq, "R", "eventail", (.42, .90, .10), (0, 0, 1), (.080, .028, p + .010), ouvert, (.078, .043, p + .021), maxi=(75, 100, 60)),
        "beignet": _prise(sq, "R", "beignet", (.80, .60, .0), (0, 0, 1), (.116, .016, p + .022), ouvert, (.088, .032, p + .040), maxi=(55, 50, 40)),
        "parapluie_guide": _prise(sq, "R", "parapluie_guide", (.28, .96, .0), (0, 0, 1), (.080, .000, p + .0145), ouvert, (.082, .026, p + .036)),
        "appareil_photo": _prise(sq, "R", "appareil_photo", (.20, .98, 0), (-1, .15, -.05), (.066, .004, p + .016), ouvert, (.050, .034, p + .036), maxi=(70, 90, 60)),
    }
    # torchon à plat sous la paume, main ouverte dessus
    B = sq.base_main["R"]
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = np.stack([A(0, 1, 0), A(1, 0, 0), A(0, 0, -1)], -1), A(.085, .004, p + .004)
    os_ = np.eye(4)
    os_[:3, :3], os_[:3, 3] = B @ m[:3, :3], B @ m[:3, 3]
    if np.linalg.det(os_[:3, :3]) < 0:                             # axes de la main droite indirects : le torchon est symétrique, on retourne x
        m[:3, 0], os_[:3, 0] = -m[:3, 0], -os_[:3, 0]
    d["chiffon"] = {"M": m, "os": os_, "doigts": None, "nom": "chiffon"}
    return d


def mains(sq):
    """Mains sans objet, pour les deux côtés."""
    r = {}
    for c in "RL":
        r[c] = {
            "souple": plis(sq, c, [(14, 20, 12), (18, 24, 14), (22, 27, 16), (26, 28, 16)], pouce=((0, -6, 8), (12, 10), 4)),
            "ouverte": plis(sq, c, [(2, 6, 4), (3, 6, 4), (4, 7, 5), (6, 9, 6)], (5, 1, -3, -8), ((0, -4, -6), (4, 4), 0)),
            "demi": plis(sq, c, [(34, 42, 22), (38, 46, 24), (42, 48, 26), (44, 48, 26)], pouce=((0, -10, 14), (22, 22), 8)),
            "poing": plis(sq, c, [(62, 82, 48), (66, 86, 50), (70, 86, 50), (72, 84, 50)], pouce=((10, -16, 24), (32, 38), 14)),
            "index": plis(sq, c, [(4, 6, 4), (58, 78, 45), (66, 84, 48), (70, 84, 48)], pouce=((10, -14, 22), (30, 36), 12)),
            "plate": plis(sq, c, [(8, 8, 5), (8, 8, 5), (9, 9, 6), (12, 11, 7)], (1, 0, 0, -2), ((0, -8, 4), (8, 8), 0)),
            "appui": plis(sq, c, [(42, 48, 24), (44, 50, 26), (46, 50, 26), (46, 48, 26)], (3, 1, -1, -4), ((0, -14, 10), (14, 14), 4)),
        }
    return r


# ------------------------------------------------------------------ bases
def debout(sq, n, clip="attente_longue", graine=1, poids=None, vivant=True):
    """Personnage debout : clip d'attente refermé, passage du poids d'une jambe à l'autre (`poids` : clés (t, -1 droite .. 1 gauche)), respiration. Rend l'animation et ses appuis."""
    src, t0 = {"F": ("idle_neutral_01", 70), "M": ("idle_neutral_02", 70)}[sq.g]
    N = len(sq.clip(src)[0])
    pas = min(1., (N - 1 - t0) / n)
    an = Anim.base(sq, src, n, t0, pas, 40)
    ap = {c: (w[0], g[0]) for c, (w, g) in an.appuis().items()}
    if vivant:
        an.B = an.B + bruit(n, 1, graine, 1, 4, 3) * A(.006, .005, .0015)
        an.fk()
        an.tourne("Spine1", A(0, 0, 1), bruit(n, 1.6, graine + 1, 1, 4))
        an.tourne("Neck", A(0, 0, 1), bruit(n, 2.5, graine + 2, 1, 5))
        an.tourne("Head", A(1, 0, 0), bruit(n, 1.4, graine + 3, 1, 5))
    if poids:
        bascule(an, courbe(poids, n, n / FPS, 5))
    return an, ap


def bascule(an, p, amp=1., tot=.030):
    """Poids du corps sur la jambe gauche (p = 1) ou droite (-1) : le bassin glisse et la hanche libre descend, le buste revient à l'aplomb, la tête reste droite."""
    k = ech(an, False)
    an.B = an.B + np.stack([tot * k * p, 0 * p, -.007 * np.abs(p) * amp], -1)
    an.fk()
    av = A(0, -1, 0)
    an.tourne("Pelvis", av, 3.6 * p * amp)                           # hanche d'appui haute
    an.tourne("Spine1", av, -3.0 * p * amp)
    an.tourne("Spine2", av, -2.4 * p * amp)
    an.tourne("Neck", av, 1.6 * p * amp)
    return an


def bras_souple(an, c, u=1.):
    """Bras qui pend, repris du clip de base, doigts souples ; un peu écarté pour les femmes, dont la main du clip rentre dans la cuisse."""
    if an.sq.g == "F" and not np.ndim(u) and u == 1.:
        an.tourne(c + " UpperArm", A(0, -1, 0), 4.5 if c == "L" else -4.5)
    an.doigts(c, MAINS[c]["souple"], u)


# ------------------------------------------------------------------ les clips : chaque fonction rend l'animation
MAINS, PRISES = {}, {}
COTES = {"R": (-.55, .35, -1), "L": (.55, .35, -1)}


def marche_gobelet(sq):
    n = 144
    an = Anim.cycle(sq, "marche", n, 4)
    src = an.copie()
    pas = onde(n, 8, .1)                                           # deux appuis par cycle
    av = dirs(an, (0, -1, 0))
    P = trajet(an, [(0, "epaule_d", (.030, -.300, -.250)), (2.4, "epaule_d", (.040, -.310, -.235))])
    P[:, 2] += .006 * pas
    z = unit(A(0, 0, 1) + .05 * av * pas[:, None] + bruit(n, .03, 5, 1, 5, 3) * A(1, 1, 0))
    tient(an, "R", PRISES["gobelet"], P, z, dirs(an, (.90, .35, 0)), (-.45, .35, -1))
    bras_souple(an, "L", .5)
    an.tourne("Head", A(0, 0, 1), courbe([(0, 0), (1.4, 9), (2.4, 8), (3.6, -5)], n, n / FPS, 4))
    an.pieds_libres = src
    return an


def boit_debout(sq):
    n = 390
    an, ap = debout(sq, n, graine=11, poids=[(0, -.9), (3.2, -.8), (5.2, .8), (10.5, .9), (12.2, -.8)])
    g = lambda t0, t1, t2, t3, v: [(t0, 0), (t1, v), (t2, v), (t3, 0)]
    an.tete(courbe(g(1.6, 2.6, 3.7, 4.6, 9) + g(7.6, 8.6, 10.2, 11.0, 13), n, n / FPS, 3), courbe([(0, 8), (1.8, 2), (4.5, 0), (5.8, -20), (7.2, -16), (8.6, 0), (10.4, 0), (11.6, 14)], n, n / FPS, 4))
    droit = courbe([(0, 0), (1.3, 0), (2.4, 1), (3.8, 1), (5.0, 0), (7.2, 0), (8.4, 1), (10.2, 1), (11.4, 0)], n, n / FPS, 4)
    an.regarde(an.h("Head") + dirs(an, (0, -5, 0)) + A(0, 0, .9), droit, yeux=False)            # la tête revient dans l'axe pour boire
    an.jambes(ap)
    bas, bouche = ("epaule_d", (.050, -.265, -.245)), ("bouche", (-.004, -.026, -.056))
    P = trajet(an, [(0, *bas), (1.3, *bas), (1.75, "epaule_d", (.075, -.300, -.120)), (2.6, *bouche), (3.6, *bouche), (4.7, *bas), (7.3, *bas), (7.75, "epaule_d", (.075, -.300, -.120)),
                    (8.6, *bouche), (10.1, *bouche), (11.2, *bas)], 2.5)
    pen = courbe([(0, 0), (1.9, 0), (2.7, 38), (3.2, 50), (3.6, 36), (4.3, 0), (7.9, 0), (8.7, 46), (9.4, 66), (10.0, 50), (10.7, 0)], n, n / FPS, 2.5)
    # le bord touche la lèvre : le gobelet tourne autour de son bord et non de son centre
    ga, av = dirs(an, (1, 0, 0), "Head") * A(1, 1, 0), dirs(an, (0, -1, 0), "Head") * A(1, 1, 0)
    Q = rot(ga, np.radians(-pen))
    z = np.einsum("fij,j->fi", Q, A(0, 0, 1))
    r = A(0, 0, .068)
    bord = -unit(av) * .046 + r
    P = P + bord - np.einsum("fij,fj->fi", Q, bord)
    tient(an, "R", PRISES["gobelet"], P, z, dirs(an, (.80, .60, 0)), (-.62, .30, -.9))
    bras_souple(an, "L")
    an.machoire(courbe([(0, 0), (2.3, 0), (2.7, 5), (3.6, 4), (4.0, 0), (4.3, 1.5), (4.6, 0), (8.3, 0), (8.7, 5), (10.1, 4), (10.5, 0)], n, n / FPS, 1.5))
    an.respire(4)
    return an


def selfie(sq):
    n = 270
    an, ap = debout(sq, n, graine=21, poids=[(0, .9), (3.5, .7), (5.2, -.6), (7.5, .6)])
    T = n / FPS
    an.buste(courbe([(0, -4), (4, -6), (6.5, -3)], n, T, 5), courbe([(0, 3), (4.5, 5), (7, 2)], n, T, 5), 8)
    an.jambes(ap)
    P = trajet(an, [(0, "epaule_d", (.015, -.475, .215)), (2.6, "epaule_d", (.015, -.475, .215)), (3.8, "epaule_d", (.050, -.465, .260)), (6.0, "epaule_d", (.045, -.465, .255)), (7.4, "epaule_d", (-.010, -.475, .200))], 3)
    P = P + bruit(n, .004, 7, 2, 9, 3)
    for _ in range(2):
        an.regarde(P + A(0, 0, .05), .92, maxi=50)
    an.tete(0, 0, courbe([(0, 7), (2.6, 9), (3.9, -7), (6.0, -5), (7.4, 6)], n, T, 3))
    an.yeux(P + A(0, 0, .055))
    vers = unit(point(an, "oeil", (0, 0, 0)) - P)
    z = unit(A(0, 0, 1) + .10 * dirs(an, (1, 0, 0)))
    tient(an, "R", PRISES["photo"], P, z, vers, (-.75, .15, -1), torsion=.55)
    hanche(an, "L")
    an.respire(3)
    return an


def photo_telephone(sq):
    n = 270
    an, ap = debout(sq, n, graine=31, poids=[(0, -.6), (4, -.5), (6, .6), (8, .3)])
    T = n / FPS
    pan = courbe([(0, -9), (1.8, -9), (4.6, 12), (6.6, 12), (8.4, -8)], n, T, 5)
    an.buste(2, 0, pan, (.1, .45, .45))
    an.jambes(ap)
    P = trajet(an, [(0, "cou", (.000, -.390, .110)), (3.0, "cou", (.000, -.390, .130)), (5.6, "cou", (.000, -.380, .115))], 4) + bruit(n, .003, 9, 2, 9, 3)
    P = P + (dirs(an, (0, -1, 0)) * A(1, 1, 0)) * courbe([(0, 0), (6.8, 0), (7.4, -.03), (8.2, -.02)], n, T, 3)[:, None]
    for _ in range(2):
        an.regarde(P + A(0, 0, .02), .9)
    vers = unit(point(an, "oeil", (0, 0, 0)) - P)
    pr = PRISES["photo"]
    tient(an, "R", pr, P, A(0, 0, 1), vers, (-.55, .10, -1), torsion=.55)
    # la main gauche soutient l'autre bord, un peu plus bas ; l'index vient toucher l'écran
    dr = np.cross(vers, A(0, 0, 1))                               # droite du téléphone vue de celui qui le tient, à l'envers : gauche du corps
    g = unit(np.cross(A(0, 0, 1), vers)) * -1
    W = P + g * .078 * ech(an) - A(0, 0, .095) * ech(an) - vers * .012
    main_libre(an, "L", W, unit(-g * .45 + A(0, 0, 1) * .85 - vers * .28), unit(vers * .75 - g * .65 + A(0, 0, .1)), (.55, .10, -1), torsion=.55)
    an.doigts("L", plis(sq, "L", [(26, 34, 18), (32, 38, 20), (38, 40, 22), (42, 42, 22)], pouce=((0, -14, 10), (10, 14), 2)))
    an.respire(3, .7)
    return an


def regarde_telephone(sq):
    n = 450
    an = Anim.base(sq, "telephone", n, {"M": 330, "F": 120}[sq.g], 1., 60)
    ap = {c: (w[0], g[0]) for c, (w, g) in an.appuis().items()}
    T = n / FPS
    bascule(an, courbe([(0, .5), (5, .6), (7.5, -.6), (13, -.5)], n, T, 6), .8)
    an.jambes(ap)
    P = trajet(an, [(0, "epaule_d", (.110, -.345, -.075)), (6, "epaule_d", (.105, -.350, -.060)), (9, "epaule_d", (.115, -.340, -.085))], 5) + bruit(n, .003, 3, 2, 8, 3)
    leve = courbe([(0, 0), (9.4, 0), (10.1, 1), (11.6, 1), (12.4, 0)], n, T, 2.5)     # un coup d'oeil devant soi
    loin = an.h("Head") + dirs(an, (.35, -3, -.1))
    for _ in range(2):
        an.regarde(P + (loin - P) * leve[:, None], .95, maxi=45, reste=16.)
    an.yeux(P + (loin - P) * leve[:, None])
    vers = unit(point(an, "oeil", (0, 0, 0)) - P)
    z = unit(A(0, 0, 1) - .12 * dirs(an, (1, 0, 0)) + .25 * dirs(an, (0, -1, 0)))
    pr = PRISES["telephone"]
    tient(an, "R", pr, P, z, vers, (-.35, .30, -1), torsion=.6)
    # le pouce fait défiler l'écran, par salves
    def coup(t):
        return [(t, 0), (t + .16, 1), (t + .42, 0)]
    d = courbe(sum((coup(t) for t in (.6, 1.5, 3.1, 4.0, 4.7, 7.0, 7.8, 13.2)), []), n, T, .8)
    for o, a in (("Finger0", -7), ("Finger01", 10), ("Finger02", 16)):
        k = sq.i["R " + o]
        an.L[:, k] = an.L[:, k] @ rot(A(0, 0, 1), np.radians(a * d))
    an.fk()
    if sq.g == "F":
        bras_souple(an, "L")
    else:
        hanche(an, "L")
    return an


def eventail(sq):
    n = 330
    an, ap = debout(sq, n, graine=41, poids=[(0, .9), (4.4, .8), (6.2, -.8), (9.6, -.7)])
    T = n / FPS
    an.tete(courbe([(0, 3), (3.2, 7), (5.6, 2), (8.0, 9), (10, 4)], n, T, 5), courbe([(0, -6), (2.8, 10), (5.2, 14), (7.0, -10), (9.6, -12)], n, T, 5))
    an.jambes(ap)
    P = trajet(an, [(0, "epaule_d", (.095, -.250, -.030)), (3.6, "epaule_d", (.105, -.250, -.010)), (6.5, "epaule_d", (.080, -.260, -.045))], 5)
    x = np.arange(n + 1) / n
    ph = TAU * 23 * x + .5 * np.sin(TAU * 2 * x)                     # 23 battements, un peu inégaux
    force = courbe([(0, 1), (3.4, .85), (4.3, .35), (5.0, .3), (5.8, 1), (8.6, 1), (9.4, .55), (10.2, .9)], n, T, 4)
    a, b = np.sin(ph) * force, np.sin(ph - .55) * force             # le bout de l'éventail suit le poignet
    g, av = dirs(an, (1, 0, 0)), dirs(an, (0, -1, 0))
    P = P + av * (.013 * a)[:, None] + A(0, 0, 1) * (.004 * b)[:, None]
    z = unit(A(0, 0, 1) + g * .42 + av * (.16 + .30 * b)[:, None])
    y = unit(-av + g * .28 + A(0, 0, .3 * 1) * b[:, None])
    tient(an, "R", PRISES["eventail"], P, z, y, (-.62, .28, -1), torsion=.55)
    bras_souple(an, "L")
    an.respire(4, 1.2)
    return an


# ------------------------------------------------------------------ danses et rythme (24 temps sur 349 intervalles)
TEMPS, ND = 24, 349
bat = lambda: np.arange(ND + 1) / ND * TEMPS


def sol(sq):
    """Pied à plat de référence (orientation, hauteur de la cheville)."""
    if sq.g not in SOL:
        a = Anim.fige(sq, "idle_neutral_01", 1)
        SOL[sq.g] = {c: (a.r(c + " Foot")[0], a.h(c + " Foot")[0, 2]) for c in "LR"}
    return SOL[sq.g]


def pose_pas(an, pieds):
    """`pieds` : côté -> dict(x, y, cap, talon, pointe, z)."""
    r = {}
    for c, d in pieds.items():
        r[c] = an.pied(c, ref=sol(an.sq)[c], **d)
    an.jambes(r)
    for c, d in pieds.items():
        if "talon" in d:
            an.orteils(c, np.maximum(d["talon"], 0))
    return an


def cadence(cles, s=1.4):
    """Courbe périodique dont les instants sont donnés en temps de musique."""
    return courbe([(b / TEMPS * ND / FPS, v) for b, v in cles], ND, ND / FPS, s)


def par_mesure(f, longueur, graine=0, var=0.):
    """Répète le motif `f(mesure)` -> clés de `longueur` temps, avec une petite variation d'amplitude par mesure."""
    g = np.random.default_rng(graine)
    return sum(([(b + m * longueur, np.asarray(v, float) * (1 + var * g.uniform(-1, 1))) for b, v in f(m)] for m in range(TEMPS // longueur)), [])


def danse_1(sq):
    """Deux-temps : un pas de côté, l'autre pied rejoint et touche du bout ; genoux souples, bras fléchis qui balancent."""
    an = Anim.fige(sq, "idle_neutral_01", ND, 0)
    k, b = ech(an, False), bat()
    loin, pres = .205 * k, .055 * k
    # pied droit : posé à droite de 0,5 à 2,5 temps (le corps y est), revient toucher près du gauche de 3 à 4
    xR = cadence(par_mesure(lambda m: [(.13, pres), (.45, -loin), (3.11, -loin), (3.42, pres)], 4, 1, .05), 1.)
    zR = cadence(par_mesure(lambda m: [(.0, 0), (.27, .034), (.54, 0), (2.98, 0), (3.25, .034), (3.52, 0)], 4), .8)
    tR = cadence(par_mesure(lambda m: [(.0, 26), (.45, 6), (.6, 0), (2.7, 0), (3.1, 22), (3.5, 26)], 4), 1.)
    xL = cadence(par_mesure(lambda m: [(2.13, -pres), (2.45, loin), (5.11, loin), (5.42, -pres)], 4, 2, .05), 1.)
    zL = cadence(par_mesure(lambda m: [(2.0, 0), (2.27, .034), (2.54, 0), (4.98, 0), (5.25, .034), (5.52, 0)], 4), .8)
    tL = cadence(par_mesure(lambda m: [(2.0, 26), (2.45, 6), (2.6, 0), (4.7, 0), (5.1, 22), (5.5, 26)], 4), 1.)
    cote = cadence(par_mesure(lambda m: [(1.05, -1), (3.05, 1)], 4), 2.5)           # -1 : sur la jambe droite
    reb = -np.cos(TAU * (b - .5))                                                    # creux sur le temps
    an.B = np.stack([cote * .135 * k, an.B[:, 1] + .010, an.B[:, 2] - .040 * k + .013 * k * reb], -1)
    an.fk()
    av = A(0, -1, 0)
    an.tourne("Pelvis", av, 4.5 * cote)
    an.tourne("Pelvis", A(0, 0, 1), -7 * cote)
    an.tourne("Spine1", av, -6.5 * cote + 1.6 * onde(ND, 24, .3))
    an.tourne("Spine2", A(0, 0, 1), 11 * np.roll(cote[:-1], 2)[np.r_[0:ND, 0]])
    an.buste(5, 0, 0)
    an.tete(-1 + 2.2 * np.cos(TAU * (b - .05)), cadence([(0, 6), (5, 14), (9, 0), (13, -16), (18, -8), (22, 4)], 5), 3.5 * cote)
    y0 = .045
    pose_pas(an, {"R": dict(x=xR, y=y0, cap=16, talon=tR, z=zR), "L": dict(x=xL, y=y0 - .01, cap=16, talon=tL, z=zL)})
    for c, s, ph in (("R", -1, 0.), ("L", 1, .5)):
        bal = np.sin(TAU * (b / 4 + .06 + ph)) + .25 * np.sin(TAU * (b - .1))
        W = du_buste(an, dans_buste(an, point(an, "epaule_" + ("d" if c == "R" else "g"), (-s * .045, -.255, -.285))) + bal[:, None] * A(.035, .012, -s * .030)[None] * ech(an))
        W[:, 2] += .012 * reb
        main_libre(an, c, W, dirs(an, (-s * .42, -.82, .30)), dirs(an, (-s * .80, .25, -.45)), (s * .62, .55, -.75))
        an.doigts(c, MAINS[c]["demi"], .8)
    an.respire(6, .6)
    return an


def danse_2(sq):
    """Balancement sur place : les hanches passent d'une jambe à l'autre, les épaules répondent, une main levée à hauteur d'épaule puis l'autre."""
    an = Anim.fige(sq, "idle_neutral_01", ND, 0)
    k, b = ech(an, False), bat()
    c2 = np.sin(TAU * (b / 2 - .25))                                                 # un côté par temps
    amp = cadence([(0, .9), (6, 1.1), (12, .85), (18, 1.15)], 8)
    c2 = c2 * amp
    ret = np.sin(TAU * (b / 2 - .33)) * amp
    an.B = np.stack([c2 * .052 * k, an.B[:, 1] + .012 + .012 * np.sin(TAU * b / 2 + .6), an.B[:, 2] - .038 * k - .010 * k * np.cos(TAU * b)], -1)
    an.fk()
    av = A(0, -1, 0)
    an.tourne("Pelvis", av, 7.5 * c2)
    an.tourne("Pelvis", A(0, 0, 1), 7 * ret)
    an.tourne("Spine", av, -3.5 * ret)
    an.tourne("Spine1", av, -5.0 * ret)
    an.tourne("Spine2", av, -2.5 * ret)
    an.tourne("Spine2", A(0, 0, 1), -10 * ret)
    an.buste(4, 0, cadence([(0, -8), (6, -10), (12, 9), (18, 10)], 8))
    an.tete(cadence([(0, 2), (7, 6), (12, -4), (19, 3)], 6) + 1.8 * np.cos(TAU * b), cadence([(0, 10), (5, 4), (11, -12), (17, -8), (21, 8)], 6), -3.5 * ret)
    pose_pas(an, {"R": dict(x=-.150 * k, y=.030, cap=15, talon=np.maximum(0, c2) ** 1.5 * 13), "L": dict(x=.150 * k, y=.020, cap=17, talon=np.maximum(0, -c2) ** 1.5 * 13)})
    haut = {"R": cadence([(0, 1), (10.5, 1), (13, 0), (22, 0)], 4), "L": cadence([(0, 0), (10.5, 0), (13, 1), (22, 1)], 4)}
    for c, s in (("R", -1), ("L", 1)):
        ep, u = "epaule_" + ("d" if c == "R" else "g"), haut[c][:, None]
        lev = dans_buste(an, point(an, ep, (s * .115, -.255, .045)))
        bas = dans_buste(an, point(an, ep, (-s * .015, -.245, -.290)))
        W = du_buste(an, bas + (lev - bas) * u + np.stack([.022 * np.sin(TAU * (b - .1)), .012 * np.sin(TAU * b / 2), s * .030 * np.sin(TAU * (b / 2 - .4))], -1) * ech(an))
        f = dirs(an, (-s * .10, -.58, .78)) * u + dirs(an, (-s * .35, -.90, .10)) * (1 - u)
        nn = dirs(an, (-s * .90, -.10, -.10)) * u + dirs(an, (-s * .75, .1, -.65)) * (1 - u)
        f = unit(f + dirs(an, (1, 0, 0)) * (.16 * np.sin(TAU * (b / 2 - .45)))[:, None])
        main_libre(an, c, W, f, nn, (s * .75, .35, -.85))
        an.doigts(c, MAINS[c]["souple"])
        an.doigts(c, MAINS[c]["demi"], .35 + .35 * haut[c])
    an.respire(6, .6)
    return an


def danse_3(sq):
    """Deuxième ligne : pas marqués sur place, genou qui monte, rebond, buste qui roule ; un bras levé qui pompe en mesure, puis les deux bras fléchis."""
    an = Anim.fige(sq, "idle_neutral_01", ND, 0)
    k, b = ech(an, False), bat()
    # pied droit en l'air entre 0 et 1 (posé sur le temps 1), gauche entre 1 et 2
    def air(ph):
        u = np.mod(b + ph, 2)
        v = np.where(u < .92, np.sin(np.pi * np.clip(u / .92, 0, 1)) ** 1.3, 0)
        return lisse(v, .8)
    aR, aL = air(0), air(1)
    fort = cadence([(0, 1), (8, .9), (11, 1.1), (13, .65), (20, .7), (22, 1)], 6)
    cote = np.sin(TAU * (b / 2 - .27))                                               # -1 : appui droit (temps 1 à 2) ; pendant que le droit est en l'air, appui gauche
    cote = -np.sin(TAU * (b / 2 + .5 - .02)) * 1.
    reb = np.cos(TAU * (b - .5))
    an.B = np.stack([cote * .045 * k, an.B[:, 1] + .006, an.B[:, 2] - .048 * k + .017 * k * reb], -1)
    an.fk()
    av = A(0, -1, 0)
    an.tourne("Pelvis", av, 3.5 * cote)
    an.tourne("Pelvis", A(0, 0, 1), 9 * np.sin(TAU * (b / 2 + .05)))
    an.buste(cadence([(0, -5), (9, -6), (14, 11), (19, 12), (22, 0)], 6), -5 * cote, -13 * np.sin(TAU * (b / 2 + .02)), (.15, .4, .45))
    an.tete(cadence([(0, 6), (9, 8), (14, -4), (19, -2)], 6) + 2.5 * reb, cadence([(0, -6), (4, 10), (9, -12), (15, 8), (20, -8)], 6), 3 * cote)
    dy = .055 * k
    pose_pas(an, {"R": dict(x=-.105 * k, y=.040 - aR * dy * fort, cap=14, talon=24 * aR * fort, z=.135 * k * aR * fort), "L": dict(x=.105 * k, y=.035 - aL * dy * fort, cap=14, talon=24 * aL * fort, z=.135 * k * aL * fort)})
    h = cadence([(0, 1), (11, 1), (13.5, 0), (21, 0)], 5)[:, None]
    P1 = dans_buste(an, point(an, "epaule_d", (-.075, -.150, .455)))
    P0 = dans_buste(an, point(an, "epaule_d", (.020, -.275, -.215)))
    cercle = np.stack([.040 * np.cos(TAU * b), .020 * np.sin(TAU * b), .045 * np.sin(TAU * b / 1. + .4)], -1)
    # axes locaux de Spine2 : x vers le haut
    W = du_buste(an, P0 + (P1 - P0) * h + (cercle * h + np.stack([.045 * np.sin(TAU * (b / 2 + .1)), 0 * b, 0 * b], -1) * (1 - h)) * ech(an))
    f = dirs(an, (.10, -.20, 1)) * h + dirs(an, (.40, -.85, .35)) * (1 - h) + dirs(an, (1, 0, 0)) * (.22 * np.sin(TAU * (b - .15)))[:, None] * h
    main_libre(an, "R", W, f, dirs(an, (.25, -1, .1)) * h + dirs(an, (.80, .2, -.4)) * (1 - h), (-1, .10, -.35))
    an.doigts("R", MAINS["R"]["demi"])
    W = du_buste(an, dans_buste(an, point(an, "epaule_g", (.050, -.235, -.250))) + np.stack([-.045 * np.sin(TAU * (b / 2 + .1)), .015 * np.sin(TAU * b), 0 * b], -1) * ech(an))
    main_libre(an, "L", W, dirs(an, (-.45, -.80, .35)), dirs(an, (-.75, .25, -.5)), (.95, .30, -.40))
    an.doigts("L", MAINS["L"]["demi"])
    an.respire(8, .7)
    return an


def tape_du_pied(sq):
    """Écoute un orchestre : le poids sur la jambe gauche, l'avant du pied droit bat la mesure, la tête suit, la main droite tape la cuisse sur les temps forts, l'autre sur la hanche."""
    an, ap = debout(sq, ND, graine=61, poids=[(0, .9), (4, 1.0), (8, .85)])
    k, b = ech(an, False), bat()
    coup = np.clip(np.cos(TAU * (b - .5)), -1, 1)
    leve = lisse(np.maximum(0, .5 + .5 * coup) ** 1.4, 1.)                            # à plat sur le temps, levé entre deux
    fort = cadence([(0, 1), (7, .9), (8, 1), (15, 1), (16.5, .5), (18, .55), (20, 1)], 5)
    an.B[:, 2] += .0035 * k * coup
    an.fk()
    an.tourne("Spine1", A(1, 0, 0), .9 * np.cos(TAU * (b - .05)))
    an.tourne("Spine2", A(0, -1, 0), 1.6 * np.sin(TAU * (b / 2 + .2)))
    an.tete(-1.5 - 3.0 * np.cos(TAU * (b - .06)) * fort, cadence([(0, -10), (6, -12), (9, 6), (15, 8), (20, -6)], 6), 2.4 * np.sin(TAU * (b / 2 + .2)))
    w = ap["R"][0]
    p = {"L": tuple(np.broadcast_to(x, (ND + 1,) + x.shape) for x in ap["L"]), "R": an.pied("R", w[0] - .015, w[1] - .075 * k, 24, pointe=13 * leve * fort, ref=sol(sq)["R"])}
    an.jambes(p)
    frap = lisse(np.maximum(0, .5 + .5 * np.cos(TAU * (b / 2 - .5))) ** 1.2, 1.)       # une frappe tous les deux temps
    W = trajet(an, [(0, "bassin", (-.250, -.075, .000)), (6, "bassin", (-.250, -.075, .000))])
    W = W + dirs(an, (-.55, -.75, .30)) * (.055 * frap * fort)[:, None]
    main_libre(an, "R", W, dirs(an, (.16, -.52, -.84)), dirs(an, (.93, .38, -.05)), (-.75, .60, -.6), epaule=.4)
    an.doigts("R", MAINS["R"]["plate"])
    hanche(an, "L")
    an.respire(4)
    return an


def hanche(an, c, u=1.):
    """Main posée sur la hanche, le pouce derrière."""
    s = 1 if c == "L" else -1
    d = (s * .276, .045, .122) if an.sq.g == "M" else (s * .222, .050, .137)
    main_libre(an, c, trajet(an, [(0, "bassin", d), (an.n / FPS / 2, "bassin", d)]), dirs(an, (-s * .10, -.86, -.48), "Pelvis"), dirs(an, (-s * .97, .10, .12), "Pelvis"), (s * 1., .55, .05), u, epaule=.4)
    an.doigts(c, plis(an.sq, c, [(12, 16, 10), (14, 18, 10), (16, 20, 11), (18, 20, 12)], (4, 1, -2, -5), ((0, -22, -14), (6, 6), -4)), u)


def applaudit_debout(sq):
    """Applaudissements captés (claphands_01) : fenêtre calée sur un nombre entier de claquements, refermée."""
    R, B = sq.clip("claphands_01")
    a = Anim.de_monde(sq, R, B)
    d = np.linalg.norm(a.h("R Finger2") - a.h("L Finger2"), axis=-1)
    t0, t1, m = {"M": (45, 150), "F": (110, 400)}[sq.g] + (0,)
    mini = [i for i in range(t0, t1) if d[i] == d[max(0, i - 4):i + 5].min() and d[i] < np.percentile(d[t0:t1], 35)]
    n = 210
    deb = mini[0]
    fin = min(mini, key=lambda i: abs(i - deb - n)) if mini[-1] - deb > n else mini[-1]
    reps = 1 if fin - deb > n * .8 else round(n / (fin - deb))
    n1 = n // reps
    an = Anim.base(sq, "claphands_01", n1, deb, (fin - deb) / n1, min(12, deb - 1))
    print("INFO applaudit", sq.g, "claquements", len([i for i in mini if deb <= i < fin]) * reps, "source", deb, fin, "x", reps)
    if reps > 1:
        an = Anim(sq, np.concatenate([an.L[:-1]] * reps + [an.L[:1]]), np.concatenate([an.B[:-1]] * reps + [an.B[:1]]))
    n = an.n
    ap = {c: (w[0], g[0]) for c, (w, g) in an.appuis().items()}
    bascule(an, courbe([(0, .6), (2.4, .5), (4.2, -.6), (6.2, -.5)], n, n / FPS, 5))
    an.tete(courbe([(0, 2), (2.5, 6), (5, 1)], n, n / FPS, 5), courbe([(0, -6), (2.6, 9), (5.2, 4)], n, n / FPS, 5))
    an.jambes(ap)
    return an


# ------------------------------------------------------------------ balcon, rue
RAMPE = (-.34, 1.00)                                             # ligne d'appui du garde-corps : devant le personnage, hauteur du dessus (lisse à 0,975, crête de fonte à 1,045)


def accoude(sq, n, graine, bras_, cote=0., vrille=0., recul=.10, pieds=None, regards=()):
    """Buste penché sur le garde-corps : la flexion est réglée image par image pour que les coudes de `bras_` (côté -> (x du coude, direction de l'avant-bras)) posent sur la lisse."""
    an = Anim.fige(sq, "idle_neutral_01", n, 0)
    k, e = ech(an, False), ech(an)
    if sq.g == "F":                                                # buste et bras plus courts : plus près de la lisse
        recul -= .085
        pieds = {c: dict(d, y=d["y"] - .075) for c, d in pieds.items()}
    recul, pieds = recul - .02, {c: dict(d, y=d["y"] - .02) for c, d in pieds.items()}
    an.B = an.B * A(0, 0, 1) + A(0, recul, -.022 * k) + bruit(n, 1, graine, 1, 3, 3) * A(.012, .005, .002) + np.stack([cote * .035 * UN(an), 0 * UN(an), 0 * UN(an)], -1)
    an.fk()
    an.tourne("Pelvis", A(1, 0, 0), 13)
    an.tourne("Pelvis", A(0, -1, 0), 4.5 * cote)
    zc = RAMPE[1] + .043 * e                                        # axe de l'avant-bras au-dessus de la lisse
    but = {c: A(x * k, RAMPE[0] + .015, zc) for c, (x, _) in bras_.items()}
    a = np.linalg.norm(sq.off[sq.i["R Forearm"]])
    pench = np.full(n + 1, 25.)
    base = an.copie()
    for _ in range(14):
        an = base.copie()
        an.buste(pench, -3. * cote, vrille + bruit(n, 1.5, graine + 1, 1, 3))
        for c in bras_:
            an.tourne(c + " Clavicle", A(0, -1, 0), (-1 if c == "L" else 1) * 7.)     # le poids monte les épaules
        err = np.mean([np.linalg.norm(an.h(c + " UpperArm") - p, axis=-1) - a * .985 for c, p in but.items()], 0)
        pench = np.clip(pench + err * 130, 4, 62)
    an.pench = pench
    respi = onde(n, max(2, round(n / FPS / 4)))
    an.tourne("Neck", A(1, 0, 0), .8 * respi)
    pose_pas(an, pieds)
    for c, (x, dir_) in bras_.items():
        b = np.linalg.norm(sq.off[sq.i[c + " Hand"]])
        d = unit(A(*dir_))
        W = but[c] + d * b
        s = 1 if c == "L" else -1
        main_libre(an, c, np.tile(W, (n + 1, 1)), np.tile(unit(d + A(-s * .10, 0, -.16)), (n + 1, 1)), np.tile(A(-s * .55, .10, -.75), (n + 1, 1)), np.tile(unit(but[c] - an.h(c + " UpperArm").mean(0)), (n + 1, 1)), epaule=0)
        an.err_coude = max(getattr(an, "err_coude", 0), float(np.abs(an.h(c + " Forearm") - but[c]).max()))
        an.doigts(c, MAINS[c]["souple"])
    print("INFO accoude", sq.g, "flexion", pench.min().round(1), pench.max().round(1), "écart des coudes (mm)", round(1000 * an.err_coude, 1))
    return an


def accoude_balcon_1(sq):
    """Les deux avant-bras sur le garde-corps, mains croisées au-dessus de la rue, un pied en arrière sur la pointe."""
    n = 420
    T = n / FPS
    an = accoude(sq, n, 71, {"R": (-.235, (.72, -.62, .02)), "L": (.235, (-.70, -.70, .06))}, cote=1., recul=.115,
                 pieds={"L": dict(x=.095, y=.080, cap=14), "R": dict(x=-.045, y=.235, cap=10, talon=38. + bruit(n, 3, 72, 1, 3))})
    lac = courbe([(0, -30), (3.0, -26), (5.0, 18), (8.2, 26), (9.6, 2), (11.8, -8)], n, T, 5)
    haut = courbe([(0, -26), (3.0, -24), (5.0, -30), (8.2, -18), (9.6, -30), (12, -30)], n, T, 5)
    c = np.stack([np.sin(np.radians(lac)), -np.cos(np.radians(lac)), np.tan(np.radians(haut))], -1)
    an.regarde(an.h("Head") + c * 6, .9, reste=7.)
    k = an.sq.i["R Finger1"]
    for j, d in ((1, 5), (2, 6), (3, 6), (4, 5)):                     # les doigts bougent un peu
        o = an.sq.i[f"R Finger{j}"]
        an.L[:, o] = an.L[:, o] @ rot(A(0, 0, 1), np.radians(bruit(n, d, 80 + j, 1, 6)))
    return an.fk()


def accoude_balcon_2(sq):
    """Un coude posé, l'autre main sur la lisse, buste tourné : regarde passer les gens, puis au loin."""
    n = 420
    T = n / FPS
    an = accoude(sq, n, 91, {"R": (-.200, (.80, -.55, .04))}, cote=-1., vrille=16., recul=.085,
                 pieds={"R": dict(x=-.120, y=.060, cap=12), "L": dict(x=.115, y=.130, cap=20)})
    k = ech(an, False)
    W = A(.330 * k, RAMPE[0] + .070, RAMPE[1] + .022)
    main_libre(an, "L", np.tile(W, (n + 1, 1)), np.tile(unit(A(-.12, -.93, -.32)), (n + 1, 1)), np.tile(A(0, .10, -1), (n + 1, 1)), np.tile(A(.85, .55, -.1), (n + 1, 1)), epaule=.6)
    an.doigts("L", MAINS["L"]["appui"])
    lac = courbe([(0, 24), (3.2, 30), (5.4, -12), (8.6, -20), (10.4, 10), (12.4, 16)], n, T, 5)
    haut = courbe([(0, -20), (3.2, -14), (5.4, -28), (8.6, -24), (10.4, -6), (12.4, -12)], n, T, 5)
    c = np.stack([np.sin(np.radians(lac)), -np.cos(np.radians(lac)), np.tan(np.radians(haut))], -1)
    an.regarde(an.h("Head") + c * 6, .9, reste=7.)
    return an


def salue_balcon(sq):
    """Dans la rue : lève la tête vers un balcon et salue de la main, bras haut."""
    n = 240
    an, ap = debout(sq, n, graine=101, poids=[(0, -.5), (1.6, .6), (5.4, .7), (7.2, -.4)])
    T = n / FPS
    u = courbe([(0, 0), (.7, 0), (1.6, 1), (5.2, 1), (6.3, 0)], n, T, 3)
    an.buste(-7 * u, -3 * u, 6 * u)
    an.jambes(ap)
    but = an.h("Head").mean(0) + A(-.9, -5.0, 3.1)
    v = courbe([(0, .0), (.5, .15), (1.2, 1), (5.7, 1), (6.9, 0)], n, T, 3)
    an.regarde(but, v)
    x = np.arange(n + 1) / FPS
    env = courbe([(0, 0), (1.5, 0), (2.0, 1), (4.7, 1), (5.3, 0)], n, T, 3)
    va = np.sin(TAU * 1.55 * (x - 1.5)) * env
    P = trajet(an, [(0, "epaule_d", (-.055, -.070, -.530)), (.6, "epaule_d", (-.055, -.075, -.530)), (1.05, "epaule_d", (-.150, -.300, -.200)), (1.75, "epaule_d", (-.170, -.190, .395)), (5.1, "epaule_d", (-.170, -.190, .395)),
                    (5.75, "epaule_d", (-.170, -.290, -.120)), (6.6, "epaule_d", (-.055, -.070, -.530))], 3)
    g = dirs(an, (1, 0, 0))
    P = P + g * (.050 * va)[:, None]
    f, nn = orient(an, [(0, (.05, -.12, -1), (.95, .15, 0)), (.7, (.05, -.2, -1), (.95, .15, 0)), (1.2, (-.10, -.80, .25), (.5, -.3, -.8)), (1.9, (-.05, -.10, 1), (.10, -1, -.05)), (5.0, (-.05, -.10, 1), (.10, -1, -.05)),
                        (5.7, (-.10, -.80, .2), (.6, -.2, -.8)), (6.8, (.05, -.12, -1), (.95, .15, 0))], 3)
    f = unit(f + g * (.34 * np.roll(va[:-1], 2)[np.r_[0:n, 0]])[:, None])
    main_libre(an, "R", P, f, nn, (-.80, .35, -.7))
    an.doigts("R", MAINS["R"]["souple"])
    an.doigts("R", MAINS["R"]["ouverte"], u)
    bras_souple(an, "L")
    an.respire(2)
    return an


def mange_beignet(sq):
    """Beignet dans son papier : une bouchée penché en avant (le sucre tombe), mâche, regarde autour, une autre."""
    n = 390
    an, ap = debout(sq, n, graine=111, poids=[(0, .8), (4.6, .8), (6.4, -.7), (11.6, -.6)])
    T = n / FPS
    m = [(0, 0), (1.0, 0), (1.9, 1), (2.5, 1), (3.3, 0), (7.2, 0), (8.1, 1), (8.7, 1), (9.5, 0)]
    u = courbe(m, n, T, 2.5)
    an.buste(9 * u, 0, 0, (.2, .4, .4))
    an.tete(-7 * u, courbe([(0, 0), (3.4, 0), (4.6, 20), (6.0, 16), (7.2, 0), (9.8, 0), (10.8, -20), (12.2, -14)], n, T, 4))
    an.jambes(ap)
    bas, bou = ("epaule_d", (.125, -.265, -.165)), ("bouche", (-.008, -.030, -.078))
    regard = point(an, "epaule_d", (.125, -.300, -.05))
    an.regarde(regard, .45 * courbe([(0, .3), (.6, 1), (1.4, .8), (2.6, .3), (3.6, 0), (6.6, 0), (7.2, 1), (8.8, .3), (9.8, 0), (12.6, .2)], n, T, 3), maxi=40)
    P = trajet(an, [(0, *bas), (.9, *bas), (1.9, *bou), (2.45, *bou), (3.4, *bas), (7.1, *bas), (8.1, *bou), (8.65, *bou), (9.6, *bas)], 2.5)
    P = P + dirs(an, (0, -1, -.2)) * (.012 * courbe([(0, 0), (2.2, 0), (2.5, 1), (2.9, 0), (8.4, 0), (8.7, 1), (9.1, 0)], n, T, 1.5))[:, None]
    z, y = orient(an, [(0, (.10, -.35, 1), (.80, .60, 0)), (1.0, (.10, -.30, 1), (.80, .60, 0)), (1.9, (.10, .42, 1), (.75, .65, 0)), (2.5, (.10, .42, 1), (.75, .65, 0)), (3.4, (.10, -.35, 1), (.80, .60, 0)),
                       (7.2, (.10, -.30, 1), (.80, .60, 0)), (8.1, (.10, .42, 1), (.75, .65, 0)), (8.7, (.10, .42, 1), (.75, .65, 0)), (9.6, (.10, -.35, 1), (.80, .60, 0))], 2.5)
    tient(an, "R", PRISES["beignet"], P, z, y, (-.60, .25, -1), torsion=.55)
    x = np.arange(n + 1) / FPS
    mord = courbe([(0, 0), (1.5, 0), (1.85, 13), (2.15, 12), (2.4, 2), (2.8, 0), (7.7, 0), (8.05, 13), (8.35, 12), (8.6, 2), (9.0, 0)], n, T, 1.2)
    mache = courbe([(0, .4), (1.2, 0), (2.7, 0), (3.1, 1), (6.2, .8), (6.9, 0), (8.9, 0), (9.3, 1), (12.4, .7)], n, T, 4) * (1 - np.cos(TAU * round(1.5 * T) * np.arange(n + 1) / n)) / 2
    an.machoire(mord + 4.5 * mache)
    bras_souple(an, "L")
    an.respire(4)
    return an


def montre_du_doigt(sq):
    """Montre une façade, bras presque tendu, vérifie que l'autre regarde, puis laisse retomber le bras."""
    n = 240
    an, ap = debout(sq, n, graine=121, poids=[(0, .5), (1.3, -.8), (5.0, -.9), (7, .4)])
    T = n / FPS
    u = courbe([(0, 0), (.5, 0), (1.35, 1), (4.9, 1), (6.1, 0)], n, T, 3)
    an.buste(-1.5 * u, 3 * u, -16 * u)
    an.jambes(ap)
    loin = an.h("Head").mean(0) + A(-2.4, -5.2, 1.3)
    ami = an.h("Head").mean(0) + A(2.2, -2.0, -.05)
    r = courbe([(0, 0), (.3, .3), (1.0, 1), (2.7, 1), (3.3, 0), (4.0, 0), (4.6, .9), (5.3, .8), (6.2, 0)], n, T, 3)[:, None]
    e = courbe([(0, .15), (.4, .8), (5.4, .9), (7, .15)], n, T, 4)
    an.regarde(ami + (loin - ami) * r, e)
    d = unit(loin - an.h("R UpperArm").mean(0))
    L_ = (np.linalg.norm(sq.off[sq.i["R Forearm"]]) + np.linalg.norm(sq.off[sq.i["R Hand"]]))
    pt = du_buste(an, dans_buste(an, an.h("R UpperArm") + d * L_ * .945))
    P = trajet(an, [(0, "epaule_d", (-.055, -.070, -.530)), (.45, "epaule_d", (-.055, -.075, -.530)), (.85, "epaule_d", (-.070, -.300, -.260)), (1.5, "epaule_d", (-.10, -.50, .05)), (4.8, "epaule_d", (-.10, -.50, .05)),
                    (5.5, "epaule_d", (-.090, -.360, -.300)), (6.4, "epaule_d", (-.055, -.070, -.530))], 3)
    w = courbe([(0, 0), (.6, 0), (1.45, 1), (4.75, 1), (5.7, 0)], n, T, 3)[:, None]
    appui = courbe([(0, 0), (1.9, 0), (2.15, 1), (2.45, 0), (2.7, .8), (3.0, 0)], n, T, 1.5)[:, None]        # deux petits élans du bras
    P = P + (pt + d * .012 * appui + A(0, 0, .012) * appui - P) * w
    f0, n0 = orient(an, [(0, (.05, -.12, -1), (.95, .15, 0)), (6.6, (.05, -.12, -1), (.95, .15, 0)), (.8, (.05, -.7, -.5), (.95, .1, -.3)), (5.6, (.05, -.7, -.6), (.95, .1, -.3))], 3)
    f = unit(f0 * (1 - w) + (np.broadcast_to(d, f0.shape) + A(0, 0, .03)) * w)
    nn = unit(n0 * (1 - w) + dirs(an, (.80, .05, -.60)) * w)
    main_libre(an, "R", P, f, nn, (-.55, .30, -1))
    an.doigts("R", MAINS["R"]["souple"])
    an.doigts("R", MAINS["R"]["index"], courbe([(0, 0), (.7, 0), (1.3, 1), (5.0, 1), (5.7, 0)], n, T, 2))
    bras_souple(an, "L")
    an.respire(2)
    return an


def guide_parle(sq):
    """Guide : parapluie levé en repère au-dessus du groupe, l'autre main raconte (gestic_presentation_left_01)."""
    n = 420
    T = n / FPS
    an = Anim.base(sq, "gestic_presentation_left_01", n, {"M": 60, "F": 45}[sq.g], 1., 60)
    ap = {c: (w[0], g[0]) for c, (w, g) in an.appuis().items()}
    av, _ = an.axes()
    lac = lisse(np.degrees(np.arctan2(av[:, 0], -av[:, 1])), 5)
    an.tourne("Spine1", A(0, 0, 1), -.5 * lac)                       # le clip se tourne beaucoup vers sa gauche : le guide reste tourné vers son groupe
    an.jambes(ap)
    P = trajet(an, [(0, "epaule_d", (-.045, -.235, .150)), (4.5, "epaule_d", (-.055, -.225, .185)), (9.0, "epaule_d", (-.030, -.245, .130))], 6)
    for o in S.DOIGTS:                                               # à-coup du pouce gauche dans le clip source
        k = sq.i["L " + o]
        q = quat(an.L[:, k])
        for i in range(1, n + 1):
            q[i] = -q[i] if (q[i] * q[i - 1]).sum() < 0 else q[i]
        if (q[0] * q[-1]).sum() > 0:
            an.L[:, k] = mat(lisse(q, 3))
    an.fk()
    P = lisse(P, 7)                                                  # le bras amortit les mouvements du buste
    z = unit(A(0, 0, 1) + bruit(n, .05, 131, 1, 6, 3) * A(1, 1, 0) + A(-.06, -.10, 0))
    tient(an, "R", PRISES["parapluie_guide"], P, z, unit(A(.85, .50, 0)), (-.62, .22, -1), torsion=.55)
    return an


def essuie_front(sq):
    """Chaleur d'août : s'essuie le front du revers de la main, secoue les doigts, souffle, les épaules retombent."""
    n = 240
    an, ap = debout(sq, n, graine=141, poids=[(0, -.7), (3.6, -.7), (5.0, .6), (7.2, .3)])
    T = n / FPS
    u = courbe([(0, 0), (.6, 0), (1.35, 1), (2.7, 1), (3.5, 0)], n, T, 3)
    an.tete(courbe([(0, 0), (1.3, -9), (2.6, -5), (4.3, 9), (5.6, 7), (7, 0)], n, T, 4), courbe([(0, 0), (1.3, 7), (2.7, -8), (4.2, -4), (6, 6)], n, T, 4))
    an.buste(4 * u, 0, 0, (.1, .4, .5))
    an.jambes(ap)
    # poignet : le dos de la main touche le front et glisse de la gauche vers la droite
    P = trajet(an, [(0, "epaule_d", (-.055, -.070, -.530)), (.5, "epaule_d", (-.055, -.075, -.530)), (.95, "epaule_d", (-.040, -.330, -.150)), (1.4, "front", (-.055, -.046, .004)), (2.55, "front", (-.120, -.034, .006)),
                    (2.95, "epaule_d", (-.090, -.310, .060)), (3.35, "epaule_d", (-.110, -.300, -.300)), (4.3, "epaule_d", (-.055, -.070, -.530))], 2.4)
    f, nn = orient(an, [(0, (.05, -.12, -1), (.95, .15, 0)), (.5, (.05, -.15, -1), (.95, .15, 0)), (.95, (.45, -.55, .60), (.2, -.75, -.6)), (1.4, (.97, -.02, .22), (.0, -1, .0)), (2.55, (.93, -.26, .22), (-.25, -.95, .05)),
                        (3.0, (.30, -.90, .20), (.1, -.35, -.9)), (3.4, (.05, -.75, -.60), (.5, .2, -.7)), (4.4, (.05, -.12, -1), (.95, .15, 0))], 2.4)
    w = courbe([(0, 0), (.9, 0), (1.35, 1), (2.6, 1), (3.0, 0)], n, T, 2.4)[:, None]
    g = courbe([(0, 0), (1.4, 0), (2.55, 1), (3.2, 1)], n, T, 2.4)[:, None]
    f = f * (1 - w) + (dirs(an, (.98, .06, .20), "Head") * (1 - g) + dirs(an, (.95, -.24, .20), "Head") * g) * w
    nn = nn * (1 - w) + (dirs(an, (0, -1, 0), "Head") * (1 - g) + dirs(an, (-.24, -.96, .05), "Head") * g) * w
    main_libre(an, "R", P, f, nn, (-.95, -.05, -.45), torsion=.6)
    an.doigts("R", MAINS["R"]["souple"])
    sec = courbe([(0, 0), (3.1, 0), (3.3, 1), (3.5, -.2), (3.68, .8), (3.9, 0)], n, T, .8)
    an.tourne("R Hand", dirs(an, (1, 0, 0)), 20 * sec)
    s = courbe([(0, 0), (4.0, 0), (4.6, 1), (5.4, -1), (6.4, 0)], n, T, 4)                        # grande inspiration, épaules qui retombent
    an.tourne("Spine2", A(1, 0, 0), -2.2 * s)
    for c, q in (("L", -1), ("R", 1)):
        an.tourne(c + " Clavicle", A(0, -1, 0), q * 4 * s)
    an.machoire(courbe([(0, 0), (4.7, 0), (5.1, 5), (5.8, 3), (6.4, 0)], n, T, 2))
    bras_souple(an, "L")
    return an


def promene_chien(sq):
    """Marche, laisse en main droite : l'avant-bras vers l'avant, le poing tiré par à-coups, un regard vers le chien."""
    n = 144
    an = Anim.cycle(sq, "marche", n, 4)
    src = an.copie()
    T = n / FPS
    tire = courbe([(0, 0), (.9, 0), (1.15, 1), (1.7, .3), (2.9, .1), (3.1, .7), (3.7, 0)], n, T, 2)
    P = trajet(an, [(0, "epaule_d", (-.055, -.285, -.395)), (2.4, "epaule_d", (-.050, -.295, -.385))])
    P[:, 2] += .010 * onde(n, 8, .15) - .018 * tire
    P[:, 1] += -.040 * tire
    main_libre(an, "R", P, dirs(an, (.22, -.92, -.38)), dirs(an, (.90, .25, -.25)), (-.50, .65, -.8), epaule=.6)
    an.doigts("R", MAINS["R"]["poing"], .92)
    bras_souple(an, "L", .5)
    an.tourne("Spine2", A(0, 0, 1), -2.5 * tire)
    an.tete(courbe([(0, -4), (.8, -5), (1.6, -19), (2.6, -17), (3.4, -4)], n, T, 4), courbe([(0, 0), (.8, 2), (1.6, -17), (2.6, -15), (3.5, 2)], n, T, 4))
    an.pieds_libres = src
    return an


MUR = .24                                                         # plan du mur derrière le personnage


def adosse_mur(sq):
    """Dos au mur, un pied à plat contre lui, bras croisés ; regarde passer les gens."""
    n = 420
    T = n / FPS
    an = Anim.fige(sq, "idle_neutral_01", n, 0)
    k = ech(an, False)
    dos, talon = {"M": (-.030, -.026), "F": (-.022, -.014)}[sq.g]    # épaisseur du dos et de la semelle, mesurée sur les personnages habillés
    an.B = an.B * A(0, 0, 1) + A(.030, MUR - .150 * k + dos, -.030 * k - (.012 if sq.g == "F" else 0)) + bruit(n, 1, 151, 1, 3, 3) * A(.004, 0, .0015)
    an.fk()
    an.tourne("Pelvis", A(1, 0, 0), -5)
    an.tourne("Pelvis", A(0, -1, 0), 3.5)
    an.tourne("Spine1", A(0, -1, 0), -3)
    an.buste(-1 + bruit(n, .8, 152, 1, 3), 0, bruit(n, 1.5, 153, 1, 3), (.1, .3, .6))
    G0, h0 = sol(sq)["R"]
    # pied droit contre le mur : la semelle regarde le mur, la pointe vers le bas et un peu en dehors
    WR = A(-.105 * k, MUR - .098 + talon, .400 * k)
    p = {"L": an.pied("L", .070 * k, MUR - (.375 if sq.g == "M" else .350), 12, ref=sol(sq)["L"]), "R": (np.tile(WR, (n + 1, 1)), np.tile(rot(A(1, 0, 0), math.radians(68)) @ G0, (n + 1, 1, 1)))}
    an.jambes(p, {"R": A(-.12, -1, .1), "L": A(.1, -1, 0)})
    # bras croisés : l'avant-bras droit dessus, la main gauche glissée sous le bras droit
    bz = 0. if sq.g == "M" else -.035
    av = -.030 if sq.g == "M" else 0.
    main_libre(an, "L", trajet(an, [(0, "buste", (-.105, -.205 + av, -.125 + bz)), (7, "buste", (-.103, -.203 + av, -.123 + bz))], 6), dirs(an, (-.90, .30, .10)), dirs(an, (.25, .90, .05)), (.60, .05, -1), torsion=.55, epaule=.5)
    an.doigts("L", MAINS["L"]["souple"])
    main_libre(an, "R", trajet(an, [(0, "buste", (.070 + bz, -.255 + av, -.095 + bz)), (7, "buste", (.071 + bz, -.255 + av, -.092 + bz))], 6), dirs(an, (.88, .34, .28)), dirs(an, (-.25, .92, -.25)), (-.60, .05, -1), torsion=.55, epaule=.5)
    an.doigts("R", MAINS["R"]["souple"], 1.)
    an.doigts("R", MAINS["R"]["demi"], .4)
    lac = courbe([(0, 14), (3.0, 20), (5.2, -24), (8.6, -30), (10.6, 2), (12.6, 8)], n, T, 5)
    haut = courbe([(0, -4), (3.0, -2), (5.2, -5), (8.6, -3), (10.6, -16), (12.4, -10)], n, T, 5)
    c = np.stack([np.sin(np.radians(lac)), -np.cos(np.radians(lac)), np.tan(np.radians(haut))], -1)
    an.regarde(an.h("Head") + c * 5, .9, reste=5.)
    an.respire(4)
    return an


def photo_appareil(sq):
    """L'appareil à l'oeil, la main gauche sous l'objectif ; il l'abaisse, regarde la vue, recommence."""
    n = 300
    an, ap = debout(sq, n, graine=161, poids=[(0, .5), (4, .6), (6, -.6), (9, -.4)])
    T = n / FPS
    v = courbe([(0, 0), (.6, 0), (1.5, 1), (5.2, 1), (6.2, 0)], n, T, 3)
    an.buste(2 + 2 * v, 0, courbe([(0, -4), (2, -8), (4.8, 6), (7, 4)], n, T, 6))
    an.tete(-3 * v, 0, 4 * v)
    an.jambes(ap)
    oeil, bas = ("oeil", (-.080, -.078, -.036)), ("epaule_d", (.115, -.300, -.150))
    P = trajet(an, [(0, *bas), (.6, *bas), (1.5, *oeil), (5.1, *oeil), (6.2, *bas)], 3)
    z, y = orient(an, [(0, (0, -.45, 1), (0, 1, .45)), (.6, (0, -.45, 1), (0, 1, .45)), (1.5, (0, 0, 1), (0, 1, 0)), (5.1, (0, 0, 1), (0, 1, 0)), (6.2, (0, -.45, 1), (0, 1, .45))], 3)
    y = dirs(an, (0, 1, 0), "Head") * v[:, None] + y * (1 - v[:, None])
    an.regarde(P, .8 * (1 - v) * courbe([(0, 1), (7.0, 1), (7.8, .1), (9.2, .1)], n, T, 4), maxi=40, reste=16.)
    tient(an, "R", PRISES["appareil_photo"], P, z, y, (-.60, .20, -1), torsion=.55)
    Ro, Po = place_objet(an)
    W = Po + np.einsum("fij,j->fi", Ro, A(.105, .030, -.075))
    main_libre(an, "L", W, np.einsum("fij,j->fi", Ro, A(-.35, -.88, .25)), np.einsum("fij,j->fi", Ro, A(-.25, .20, .95)), (.45, .10, -1), torsion=.55)
    an.doigts("L", plis(sq, "L", [(34, 34, 18), (36, 36, 20), (36, 36, 20), (36, 34, 20)], pouce=((0, -18, -6), (10, 10), 0)))
    an.respire(3, .8)
    return an


COMPTOIR = (.35, 1.08)                                            # bord du comptoir devant les pieds, dessus (tools/commerces_blender.py, vendeur)


def essuie_comptoir(sq):
    """Vendeur ou barman : essuie le comptoir en grands ronds de la main droite, l'autre main posée au bord ; s'arrête, lève les yeux vers la salle, reprend."""
    n = 420
    an, ap = debout(sq, n, graine=171, poids=[(0, .6), (4.5, .5), (7, -.5), (11, -.3)])
    T, t = n / FPS, np.arange(n + 1) / FPS
    u = courbe([(0, 1), (6.2, 1), (7.4, 0), (11.4, 0), (12.6, 1)], n, T, 3)            # 1 : il essuie ; 0 : il regarde la salle
    an.buste(6 + 7 * u, 0, courbe([(0, 6), (3, -6), (6, 7), (9, 0), (12, 4)], n, T, 5), (.2, .4, .4))
    an.jambes(ap)
    ph = TAU * 7 * t / T * 1.0
    cx = courbe([(0, -.24), (3.0, -.02), (6.0, -.30), (9, -.26)], n, T, 5)
    P = np.stack([cx + .085 * np.cos(ph) * (.25 + .75 * u), -(COMPTOIR[0] + (.175 if sq.g == "M" else .115)) + .055 * np.sin(ph) * (.25 + .75 * u), np.full(n + 1, COMPTOIR[1] + .034)], -1)
    loin = an.h("Head") + np.stack([courbe([(0, 0), (7.4, -1.2), (8.6, -1.4), (10.2, 1.5), (11.2, 1.2), (12.6, 0)], n, T, 4), np.full(n + 1, -4.), np.full(n + 1, -.25)], -1)
    for _ in range(2):
        an.regarde(P * u[:, None] + loin * (1 - u[:, None]), .8, maxi=42, reste=8.)
    main_libre(an, "R", P + A(0, .085, .024), unit(A(.18, -.97, -.16)), np.broadcast_to(A(.05, .05, -1), (n + 1, 3)), (-.85, .25, -.6), torsion=.5, epaule=.5)
    an.doigts("R", MAINS["R"]["plate"])
    an.objet = ("R", PRISES["chiffon"])
    G = point(an, "monde", (.27, -(COMPTOIR[0] + (.045 if sq.g == "M" else .0)), COMPTOIR[1] + .050)) + bruit(n, .003, 172, 1, 4, 3)
    main_libre(an, "L", G, unit(A(-.12, -.97, -.12)), A(0, .05, -1), (.75, .45, -.6), torsion=.5, epaule=.5)
    an.doigts("L", MAINS["L"]["plate"])
    an.respire(4)
    return an


def range_comptoir(sq):
    """Vendeuse ou vendeur : trie et aligne ce qui est posé devant lui, des deux mains, puis relève la tête."""
    n = 390
    an, ap = debout(sq, n, graine=181, poids=[(0, -.6), (4, -.5), (6.5, .6), (10.5, .5)])
    T = n / FPS
    an.buste(courbe([(0, 9), (4.8, 11), (7.4, 4), (9.6, 4), (11, 9)], n, T, 4), 0, courbe([(0, -4), (3, 8), (6, -6), (10, 3)], n, T, 5), (.2, .4, .4))
    an.jambes(ap)
    y, z = -(COMPTOIR[0] + (.15 if sq.g == "M" else .09)), COMPTOIR[1] + .075
    R_ = trajet(an, [(0, "monde", (-.17, y, z)), (1.0, "monde", (-.05, y - .06, z + .045)), (1.7, "monde", (.03, y - .05, z)), (2.7, "monde", (-.22, y + .02, z + .05)), (3.4, "monde", (-.26, y - .03, z)), (4.6, "monde", (-.10, y - .02, z + .02)),
                    (5.6, "monde", (-.11, y, z)), (6.8, "monde", (-.13, y + .04, z)), (9.8, "monde", (-.13, y + .04, z)), (11.4, "monde", (-.24, y - .04, z + .03))], 2.6)
    L_ = trajet(an, [(0, "monde", (.16, y, z)), (1.4, "monde", (.14, y - .02, z)), (2.4, "monde", (.05, y - .06, z + .04)), (3.6, "monde", (-.03, y - .03, z)), (4.6, "monde", (.11, y - .02, z + .02)), (5.6, "monde", (.10, y, z)), (6.8, "monde", (.14, y + .04, z)),
                    (9.8, "monde", (.14, y + .04, z)), (11.0, "monde", (.22, y - .05, z + .04))], 2.6)
    u = courbe([(0, 1), (5.8, 1), (7.0, 0), (9.6, 0), (10.8, 1)], n, T, 3)[:, None]
    loin = an.h("Head") + np.stack([courbe([(0, 0), (7.0, 1.4), (8.0, 1.6), (9.2, -1.), (10.8, 0)], n, T, 4), np.full(n + 1, -4.), np.full(n + 1, -.2)], -1)
    for _ in range(2):
        an.regarde((R_ + L_) / 2 * u + loin * (1 - u), .8, maxi=42, reste=8.)
    for c, W, s in (("R", R_, -1), ("L", L_, 1)):
        W[:, 2] = np.maximum(W[:, 2], COMPTOIR[1] + .07)
        main_libre(an, c, W + A(0, .08, .02), unit(A(-s * .28, -.93, -.26)), unit(A(-s * .45, .05, -.9)), (s * .8, .3, -.7), torsion=.5, epaule=.5)
        an.doigts(c, MAINS[c]["souple"])
        an.doigts(c, MAINS[c]["demi"], courbe([(0, .1), (1.6, .7), (2.8, .2), (4.0, .7), (5.4, .5), (7, .1), (10, .1), (11.6, .7)], n, T, 2.5))
    an.respire(4)
    return an


# nom -> (fonction, posture, objet, main, clés ajoutées)
CLIPS = {
    "marche_gobelet": (marche_gobelet, "marche", "gobelet", "R", {"base": "marche"}), "boit_debout": (boit_debout, "debout", "gobelet", "R", {}),
    "selfie": (selfie, "debout", "telephone", "R", {}), "photo_telephone": (photo_telephone, "debout", "telephone", "R", {}), "regarde_telephone": (regarde_telephone, "debout", "telephone", "R", {}),
    "eventail": (eventail, "debout", "eventail", "R", {}), "danse_1": (danse_1, "debout", None, "R", {"temps": 24}), "danse_2": (danse_2, "debout", None, "R", {"temps": 24}),
    "danse_3": (danse_3, "debout", None, "R", {"temps": 24}), "tape_du_pied": (tape_du_pied, "debout", None, "R", {"temps": 24}), "applaudit_debout": (applaudit_debout, "debout", None, "R", {}),
    "accoude_balcon_1": (accoude_balcon_1, "accoude", None, "R", {"appui": [round(-100 * RAMPE[0]), round(100 * RAMPE[1])]}),
    "accoude_balcon_2": (accoude_balcon_2, "accoude", None, "R", {"appui": [round(-100 * RAMPE[0]), round(100 * RAMPE[1])]}),
    "salue_balcon": (salue_balcon, "debout", None, "R", {}), "mange_beignet": (mange_beignet, "debout", "beignet", "R", {}), "montre_du_doigt": (montre_du_doigt, "debout", None, "R", {}),
    "guide_parle": (guide_parle, "debout", "parapluie_guide", "R", {}), "essuie_front": (essuie_front, "debout", None, "R", {}), "promene_chien": (promene_chien, "marche", None, "R", {"base": "marche"}),
    "adosse_mur": (adosse_mur, "debout", None, "R", {"mur": round(100 * MUR, 1)}), "photo_appareil": (photo_appareil, "debout", "appareil_photo", "R", {}),
    "essuie_comptoir": (essuie_comptoir, "debout", "chiffon", "R", {"comptoir": [round(100 * COMPTOIR[0]), round(100 * COMPTOIR[1])]}), "range_comptoir": (range_comptoir, "debout", None, "R", {"comptoir": [round(100 * COMPTOIR[0]), round(100 * COMPTOIR[1])]}),
}


# ------------------------------------------------------------------ contrôles
def controle(nom, an):
    """Boucle, vitesse et à-coups, glissement des pieds. Rend un dictionnaire."""
    q = quat(an.L)
    ang = lambda a, b: np.degrees(2 * np.arccos(np.clip(np.abs((a * b).sum(-1)), 0, 1)))
    d = ang(q[1:], q[:-1])
    v = np.diff(an.H, axis=0)
    acc = np.diff(np.concatenate([v, v[:1]]), axis=0)               # accélération, raccord de boucle compris
    r = {"boucle_deg": round(float(ang(q[0], q[-1]).max()), 3), "boucle_mm": round(1000 * float(np.linalg.norm(an.H[0] - an.H[-1], axis=-1).max()), 2),
         "a_coup_raccord_mm": round(1000 * float(np.linalg.norm(acc[-1], axis=-1).max()), 1), "a_coup_max_mm": round(1000 * float(np.linalg.norm(acc, axis=-1).max()), 1), "vitesse_max_deg": round(float(d.max()), 1),
         "ou": "%s image %d" % (an.sq.noms[d.max(0).argmax()], d.max(1).argmax())}
    g = 0.
    if hasattr(an, "pieds_libres"):                                  # marches : mêmes pieds que le clip de base
        for o in ("L Foot", "R Foot", "L Toe0", "R Toe0"):
            g = max(g, float(np.linalg.norm(an.h(o) - an.pieds_libres.h(o), axis=-1).max()))
    else:
        for c in "LR":                                              # tant que l'avant du pied touche le sol, il ne doit pas bouger
            t = an.h(c + " Toe0")
            k = an.sq.i[c + " Foot"]
            tal = an.h(c + " Foot") + np.einsum("fij,j->fi", an.R[:, k], an.sq.Rr[k].T @ A(0, .05, -.095))
            bas_t, bas_h = t[:, 2] < t[:, 2].min() + .004, tal[:, 2] < tal[:, 2].min() + .002
            for p, b in ((t, bas_t), (tal, bas_h & ~bas_t)):
                m = b[1:] & b[:-1]
                if m.any():
                    g = max(g, float(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=-1)[m].max()))
    r["glisse_mm"] = round(1000 * g, 2)
    r["portee_mm"], r["jambe"], r["torsion_deg"] = round(1000 * getattr(an, "portee", 0), 1), round(getattr(an, "tendu", 0), 3), round(getattr(an, "torsion", 0))
    return r


ACTEURS = {"M": ("Male_Adult_03", 0), "F": ("Female_Adult_01", 0)}


def dans_le_corps(act, an, objet, images_):
    """Profondeur maximale (mm) des mains, avant-bras et de l'objet dans le tronc, la tête et les cuisses, avec l'os touché."""
    pire = {}
    for f in images_:
        act.met(an, f)
        S_, F, N = act.surface()
        bon = [any(x in n for x in ("Spine", "Pelvis", "Neck", "Head", "Thigh", "MJaw", "Cheek", "Eye", "Nose", "Lip", "Mouth")) for n in N]
        t = BVHTree.FromPolygons(S_, [q for q in F if all(bon[i] for i in q)])
        pts = []
        for c in "RL":
            for o in ("Hand", "Finger1", "Finger2", "Finger3", "Finger4", "Finger12", "Finger22", "Finger32", "Finger42", "Finger02"):
                pts.append((c + " " + o, act.P(f"{c} {o}")))
            a, b = act.P(c + " Forearm"), act.P(c + " Hand")
            pts += [(c + " avant-bras", a.lerp(b, u)) for u in (.4, .7)]
        if objet is not None:
            R, p = place_objet(an)
            M = Matrix(np.block([[R[f], p[f][:, None]], [np.zeros((1, 3)), np.ones((1, 1))]]).tolist())
            pts += [("objet", M @ v.co) for v in list(objet.data.vertices)[::7]]
        for n, p in pts:
            q, nor, i, d = t.find_nearest(p, .12)
            if q is not None and (p - q).dot(nor) < 0:
                r_ = t.ray_cast(p, nor)                                # vraiment dedans : le rayon ressort près de là
                if r_[0] is not None and r_[3] < .12 and d > pire.get(n, (0,))[0]:
                    pire[n] = (d, f)
    return {n: (round(1000 * d), f) for n, (d, f) in sorted(pire.items(), key=lambda x: -x[1][0]) if d > .004}


VUES = {"accoude_balcon_1": (-70, 180), "accoude_balcon_2": (-70, 180)}


def planches(res, dossier, verifie):
    dossier.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cam = S.scene()
    O.matieres()
    act = {g: Acteur(*ACTEURS[g]) for g in {g for g, _ in res}}
    obs = {n: O.construit(n) for n in O.OBJETS}
    decor = {}
    def boite(nom, x0, x1, y0, y1, z0, z1, col):
        me = bpy.data.meshes.new(nom)
        v = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        m = bpy.data.materials.new(nom)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (*col, 1)
        me.materials.append(m)
        o = bpy.data.objects.new(nom, me)
        bpy.context.scene.collection.objects.link(o)
        return o
    decor["accoude"] = [boite("lisse", -1.2, 1.2, RAMPE[0] - .035, RAMPE[0] + .035, .93, .975, (.03, .05, .04))] + [boite(f"b{i}", x - .008, x + .008, RAMPE[0] - .008, RAMPE[0] + .008, .08, .95, (.03, .05, .04)) for i, x in enumerate(np.arange(-1.1, 1.15, .12))]
    decor["comptoir"] = [boite("comptoir", -.9, .9, -COMPTOIR[0] - .66, -COMPTOIR[0], .0, COMPTOIR[1], (.12, .05, .02))]
    decor["mur"] = [boite("mur", -1.5, 1.5, MUR, MUR + .1, 0, 2.6, (.55, .33, .24))]
    rapports = {}
    for nom in dict.fromkeys(n for _, n in res):
        fiche = CLIPS[nom]
        rangs = []
        for d, l in decor.items():
            for o in l:
                o.hide_render = not (d == fiche[1] or (d == "mur" and nom == "adosse_mur") or (d == "comptoir" and nom.endswith("_comptoir")))
        for g in "MF":
            if (g, nom) not in res:
                continue
            an = res[g, nom]
            for h, a in act.items():
                for o in a.mail:
                    o.hide_render = h != g
            ob = obs.get(fiche[2]) if an.objet else None
            for n, o in obs.items():
                o.hide_render = o is not ob
            if verifie:
                rapports[g, nom] = dans_le_corps(act[g], an, ob, range(0, an.n, max(1, an.n // 24)))
            if not dossier:
                continue
            inst = INSTANTS.get(nom) or [an.n * q // 4 for q in range(4)]
            cases = []
            for az in VUES.get(nom, (-78, 180)):
                for f in inst:
                    f = int(f)
                    act[g].met(an, f)
                    if ob:
                        R, p = place_objet(an)
                        ob.matrix_world = Matrix(np.block([[R[f], p[f][:, None]], [np.zeros((1, 3)), np.ones((1, 1))]]).tolist())
                    S.vise(cam, (0, -.10, 1.02 if nom not in ("guide_parle", "danse_3", "salue_balcon") else 1.12), az, .25, 4.0, 66 if nom != "guide_parle" else 56)
                    cases.append(S.rend(cam, dossier / "_v.png", 250, 460))
            if ob or nom in GROS:                                    # deux gros plans : la main, le visage
                for f, az in ((inst[1], -115), (inst[2], -160 if nom not in ("selfie",) else -30)):
                    act[g].met(an, int(f))
                    if ob:
                        ob.matrix_world = Matrix(np.block([[R[int(f)], p[int(f)][:, None]], [np.zeros((1, 3)), np.ones((1, 1))]]).tolist())
                    but = act[g].P("R Finger1").lerp(act[g].P("Head"), .35)
                    S.vise(cam, but, az, .1, 1.25, 50)
                    cases.append(S.rend(cam, dossier / "_v.png", 300, 460))
            rangs.append(np.concatenate(cases, 1))
        S.ecrit_png(np.concatenate(rangs[::-1], 0), dossier / f"{nom}.png")
        print("INFO planche", dossier / f"{nom}.png")
    return rapports


INSTANTS = {"boit_debout": (20, 58, 95, 280), "selfie": (0, 70, 140, 215), "danse_1": (8, 22, 37, 51), "danse_2": (0, 14, 190, 205), "danse_3": (7, 22, 210, 224), "tape_du_pied": (0, 7, 14, 22), "salue_balcon": (0, 30, 80, 100),
            "mange_beignet": (15, 63, 110, 330), "montre_du_doigt": (0, 26, 70, 110), "essuie_front": (28, 44, 74, 100), "marche_gobelet": (0, 9, 18, 27), "promene_chien": (0, 9, 36, 54), "applaudit_debout": (0, 4, 9, 14),
            "photo_appareil": (0, 30, 80, 200), "eventail": (0, 4, 7, 11)}
GROS = {"montre_du_doigt", "adosse_mur", "essuie_front", "accoude_balcon_1", "accoude_balcon_2", "promene_chien", "applaudit_debout"}


# ------------------------------------------------------------------ sorties
def fiche_clip(nom, an):
    """Entrée de la table : l'objet dans l'os de la main, repère d'Unreal (cm, degrés)."""
    _, posture, objet, main_, plus = CLIPS[nom]
    d = {"sexes": ["F", "M"], "boucle": True, "posture": posture, "objet": objet, "main": main_, "decalage": [0., 0., 0.], "rotation": [0., 0., 0.], "duree": round(an.n / FPS, 3)}
    if an.objet:
        c, pr = an.objet
        d["decalage"], d["rotation"] = relatif_ue(np.eye(3), np.zeros(3), pr["os"][:3, :3], pr["os"][:3, 3])
    d.update(plus)
    return d


def main():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    val = lambda o: a[a.index(o) + 1] if o in a else None
    noms = a[0].split(",") if a and not a[0].startswith("--") else list(CLIPS)
    sexes = val("--sexe") or "MF"
    cache = Path(val("--cache") or Path(tempfile.gettempdir()) / "vieux_carre_clips")
    res, tables = {}, {}
    for g in sexes:
        sq = Squelette(g, cache)
        MAINS.clear()
        MAINS.update(mains(sq))
        PRISES.clear()
        PRISES.update(prises(sq))
        for nom in noms:
            an = CLIPS[nom][0](sq)
            an.L[-1], an.B[-1] = an.L[0], an.B[0]
            an.fk()
            res[g, nom] = an
            tables[g, nom] = fiche_clip(nom, an)
            print("INFO clip", g, nom, an.n, "intervalles", controle(nom, an))
    if val("--images") or "--verifie" in a:
        rap = planches(res, Path(val("--images")) if val("--images") else None, "--verifie" in a)
        for (g, nom), r in rap.items():
            print("INFO corps", g, nom, r or "rien dans le corps")
    if "--ecrit" in a:
        ecrit(res, tables, sexes)


def ecrit(res, tables, sexes):
    inv = json.loads((PASS / "passants.json").read_text(encoding="utf-8"))
    f = PASS / "clips_vie.json"
    sortie = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"format": "passants/1", "clips": {"F": {}, "M": {}}}
    for g in sexes:
        rig = S.rig_export(g)
        for (h, nom), an in res.items():
            if h != g:
                continue
            S.exporte_clip(rig, an, nom, PASS / "Animations" / g / f"{nom}.fbx")
            base = CLIPS[nom][4].get("base")
            t = tables[g, nom]
            sortie["clips"][g][nom] = {"images": an.n + 1, "fps": FPS, "duree_s": round(an.n / FPS, 3), "cycle": True, "vitesse_ms": inv["clips"][g][base]["vitesse_ms"] if base else 0.0,
                                       "bassin_xy_m": [round(float(an.B[:, i].mean()), 3) for i in (0, 1)], "bassin_z_m": [round(float(an.B[:, 2].min()), 3), round(float(an.B[:, 2].max()), 3)],
                                       "fichier": f"Animations/{g}/{nom}.fbx", "libelle": nom.replace("_", " "), "mouvement_source": "tools/pose_vie.py", "vie": True,
                                       "decalage": t["decalage"], "rotation": t["rotation"]}
            print("INFO écrit", g, nom)
    f.write_text(json.dumps(sortie, ensure_ascii=False, indent=1), encoding="utf-8")
    d = json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else {}
    for nom in dict.fromkeys(n for _, n in res):
        e = [tables[g, nom] for g in "MF" if (g, nom) in tables]
        d[nom] = dict(e[0])
        if len(e) == 2 and e[0]["objet"]:                          # mains de tailles différentes : valeurs par sexe, la moyenne pour qui n'en lit qu'une
            d[nom]["decalage"] = [round((x + y) / 2, 2) for x, y in zip(e[0]["decalage"], e[1]["decalage"])]
            d[nom]["decalage_F"], d[nom]["decalage_M"] = e[1]["decalage"], e[0]["decalage"]
        b = CLIPS[nom][4].get("base")
        if b:
            d[nom]["vitesse_ms"] = {g: inv["clips"][g][b]["vitesse_ms"] for g in "FM"}
    DATA.write_text("{\n" + ",\n".join(f" {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in d.items()) + "\n}\n", encoding="utf-8", newline="\n")
    print("INFO table", DATA, len(d), "clips")


if __name__ == "__main__":
    main()
